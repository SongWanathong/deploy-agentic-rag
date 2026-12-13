"""FastAPI entry point wiring lifespan, security middleware, CORS, and API routers."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, documents, sessions
from app.config import get_settings
from app.db.connection import close_db_pool, create_db_pool
from app.observability.tracing import init_langfuse
from app.security import RateLimitMiddleware, SecurityHeadersMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanly tear down shared database and observability clients."""
    settings = get_settings()
    settings.get_session_secret()
    app.state.db_pool = await create_db_pool(settings.database_url)
    app.state.langfuse = init_langfuse(settings)
    try:
        yield
    finally:
        await close_db_pool(getattr(app.state, "db_pool", None))


settings = get_settings()

app = FastAPI(
    title="deploy-agentic-rag",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=60, window_seconds=60)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.include_router(sessions.router)
app.include_router(documents.router)
app.include_router(chat.router)


@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe endpoint."""
    return {"status": "ok"}
