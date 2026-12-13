"""SSE streaming chat endpoint powered by PydanticAI and Langfuse tracing."""

import json
import logging
from typing import Any
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.orchestrator import stream_agent_response
from app.agent.tools import AgentDeps
from app.config import Settings, get_settings
from app.db.connection import get_pool
from app.observability.tracing import trace_chat_turn
from app.security import get_current_session, verify_csrf

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    """Validated user chat message payload."""

    message: str = Field(min_length=1, max_length=4000)


@router.get("")
async def get_history(
    session_id: str = Depends(get_current_session),
    pool: asyncpg.Pool = Depends(get_pool),
) -> dict[str, list[dict[str, Any]]]:
    """Return persisted chat messages scoped strictly to the current session."""
    rows = await pool.fetch(
        """
        SELECT id, role, content, citations, created_at
        FROM messages
        WHERE session_id = $1
        ORDER BY created_at ASC
        """,
        session_id,
    )
    return {
        "messages": [
            {
                "id": str(row["id"]),
                "role": str(row["role"]),
                "content": str(row["content"]),
                "citations": json.loads(row["citations"]) if isinstance(row["citations"], str) else row["citations"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]
    }


@router.post("", dependencies=[Depends(verify_csrf)])
async def chat_stream(
    body: ChatRequest,
    request: Request,
    session_id: str = Depends(get_current_session),
    pool: asyncpg.Pool = Depends(get_pool),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream agent tokens and citations over Server-Sent Events (SSE)."""
    user_text = body.message.strip()
    if not user_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty",
        )

    await pool.execute(
        "INSERT INTO messages (session_id, role, content) VALUES ($1, 'user', $2)",
        session_id,
        user_text,
    )

    deps = AgentDeps(pool=pool, session_id=session_id, settings=settings)
    langfuse_client = getattr(request.app.state, "langfuse", None)

    async def event_generator():
        full_tokens: list[str] = []
        citations: list[dict[str, Any]] = []

        try:
            with trace_chat_turn(langfuse_client, session_id, user_text) as trace_state:
                async for event in stream_agent_response(user_text, deps):
                    if event["type"] == "token":
                        full_tokens.append(event["content"])
                    elif event["type"] == "citations":
                        citations = event["citations"]
                    yield f"data: {json.dumps(event)}\n\n"

                assistant_text = "".join(full_tokens)
                trace_state["response_chars"] = len(assistant_text)
                trace_state["citations_count"] = len(citations)

                await pool.execute(
                    """
                    INSERT INTO messages (session_id, role, content, citations)
                    VALUES ($1, 'assistant', $2, $3::jsonb)
                    """,
                    session_id,
                    assistant_text,
                    json.dumps(citations),
                )
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception:
            logger.exception("Error while streaming chat response")
            yield f"data: {json.dumps({'type': 'error', 'message': 'Failed to generate response'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",
        },
    )
