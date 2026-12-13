"""Async PostgreSQL connection pool management with pgvector support."""

import logging
import asyncpg
from fastapi import Request
from pgvector.asyncpg import register_vector

logger = logging.getLogger(__name__)


async def _init_connection(conn: asyncpg.Connection) -> None:
    """Register pgvector codec on every new pool connection."""
    await register_vector(conn)


async def create_db_pool(database_url: str) -> asyncpg.Pool:
    """Create and validate the asyncpg connection pool."""
    if not database_url:
        raise RuntimeError("DATABASE_URL must be configured")
    # TODO(security): Enforce ssl='require' / mTLS via connection parameters in production.
    pool = await asyncpg.create_pool(
        dsn=database_url,
        min_size=2,
        max_size=10,
        init=_init_connection,
    )
    logger.info("PostgreSQL connection pool initialized")
    return pool


async def close_db_pool(pool: asyncpg.Pool | None) -> None:
    """Gracefully close the database pool."""
    if pool is not None:
        await pool.close()
        logger.info("PostgreSQL connection pool closed")


def get_pool(request: Request) -> asyncpg.Pool:
    """FastAPI dependency returning the active asyncpg pool."""
    pool: asyncpg.Pool | None = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    return pool
