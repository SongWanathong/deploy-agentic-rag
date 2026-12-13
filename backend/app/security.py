"""Session authentication, CSRF verification, security headers, and rate limiting."""

from collections import defaultdict, deque
import hashlib
import hmac
import secrets
import time
import asyncpg
from fastapi import Depends, HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import Settings, get_settings
from app.db.connection import get_pool

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


def get_session_cookie_name(settings: Settings) -> str:
    """Use __Host- prefix in production where Secure=True is guaranteed."""
    return "__Host-session_id" if settings.is_production else "session_id"


def hash_session_token(raw_token: str, settings: Settings) -> str:
    """Derive a server-side session key from the raw cookie token."""
    secret = settings.get_session_secret().encode("utf-8")
    return hmac.new(secret, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def set_auth_cookies(
    response: Response,
    raw_session_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Attach hardened session and CSRF cookies to the HTTP response."""
    cookie_name = get_session_cookie_name(settings)
    max_age = settings.session_ttl_hours * 3600
    # TODO(security): Local HTTP development disables Secure; production always requires HTTPS with Secure=True.
    secure_flag = settings.is_production

    response.set_cookie(
        key=cookie_name,
        value=raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=secure_flag,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure_flag,
        samesite="lax",
        path="/",
    )


def generate_tokens() -> tuple[str, str]:
    """Generate a pair of cryptographic session and CSRF tokens."""
    return secrets.token_urlsafe(32), secrets.token_urlsafe(32)


async def get_current_session(
    request: Request,
    pool: asyncpg.Pool = Depends(get_pool),
    settings: Settings = Depends(get_settings),
) -> str:
    """Validate session cookie against the database and return the internal session_id."""
    cookie_name = get_session_cookie_name(settings)
    raw_token = request.cookies.get(cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session required",
        )

    session_id = hash_session_token(raw_token, settings)
    row = await pool.fetchrow(
        "SELECT id FROM sessions WHERE id = $1 AND expires_at > now()",
        session_id,
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
        )
    return str(row["id"])


async def verify_csrf(request: Request) -> None:
    """Enforce Double Submit Cookie CSRF verification on state-changing requests."""
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_token or not header_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing CSRF token",
        )
    if not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token",
        )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach default hardening HTTP headers to every backend response."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window per-IP rate limiter for API endpoints."""

    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        cutoff = now - self.window_seconds

        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            return Response(
                content='{"detail":"Too many requests"}',
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                media_type="application/json",
            )

        bucket.append(now)
        return await call_next(request)
