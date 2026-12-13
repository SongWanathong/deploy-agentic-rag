"""Optional Langfuse tracing wrapper (safe no-op when credentials are unset)."""

from contextlib import contextmanager
import logging
from typing import Any, Iterator
from langfuse import Langfuse

from app.config import Settings

logger = logging.getLogger(__name__)


def init_langfuse(settings: Settings) -> Langfuse | None:
    """Initialize Langfuse client if public and secret keys are provided."""
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        logger.info("Langfuse keys not set; tracing is disabled")
        return None
    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    logger.info("Langfuse tracing initialized")
    return client


@contextmanager
def trace_chat_turn(
    client: Langfuse | None,
    session_id: str,
    query: str,
) -> Iterator[dict[str, Any]]:
    """Record a chat trace span without exposing raw session cookies or secrets."""
    state: dict[str, Any] = {"citations_count": 0, "response_chars": 0}
    if client is None:
        yield state
        return

    trace = client.trace(
        name="rag_chat_turn",
        session_id=session_id[:16],
        input={"query": query},
    )
    try:
        yield state
        trace.update(
            output={
                "response_chars": state["response_chars"],
                "citations_count": state["citations_count"],
            }
        )
    finally:
        client.flush()
