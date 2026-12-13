"""Session lifecycle endpoint using HttpOnly cookies and CSRF Double Submit tokens."""

from datetime import datetime, timedelta, timezone
import asyncpg
from fastapi import APIRouter, Depends, Request, Response

from app.config import Settings, get_settings
from app.db.connection import get_pool
from app.security import (
    CSRF_COOKIE_NAME,
    generate_tokens,
    get_session_cookie_name,
    hash_session_token,
    set_auth_cookies,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("")
async def init_session(
    request: Request,
    response: Response,
    pool: asyncpg.Pool = Depends(get_pool),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Ensure an authenticated server-side session exists and set hardened cookies."""
    cookie_name = get_session_cookie_name(settings)
    existing_raw = request.cookies.get(cookie_name)

    if existing_raw:
        existing_id = hash_session_token(existing_raw, settings)
        row = await pool.fetchrow(
            "SELECT id FROM sessions WHERE id = $1 AND expires_at > now()",
            existing_id,
        )
        if row is not None:
            csrf_token = request.cookies.get(CSRF_COOKIE_NAME) or generate_tokens()[1]
            set_auth_cookies(response, existing_raw, csrf_token, settings)
            return {"status": "active"}

    raw_token, csrf_token = generate_tokens()
    session_id = hash_session_token(raw_token, settings)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)

    await pool.execute(
        "INSERT INTO sessions (id, expires_at) VALUES ($1, $2)",
        session_id,
        expires_at,
    )
    set_auth_cookies(response, raw_token, csrf_token, settings)
    return {"status": "created"}
