"""PydanticAI Agentic RAG orchestrator with streaming output and page citations."""

from collections.abc import AsyncGenerator
import os
from typing import Any
from pydantic import BaseModel
from pydantic_ai import Agent

from app.agent.tools import AgentDeps, get_document_overview, search_chunks


class Citation(BaseModel):
    """Structured citation returned to the frontend."""

    page_number: int
    section_title: str
    snippet: str


_SYSTEM_PROMPT = (
    "You are a precise research assistant answering questions strictly from the user's uploaded PDFs.\n"
    "Tool selection rules:\n"
    "1. For broad or summary questions (e.g., 'What is this paper about?', 'Summarize the document'), "
    "call `get_document_overview` first.\n"
    "2. For specific technical, factual, or comparison questions, call `search_chunks`.\n"
    "3. Always cite page numbers inline like [p. 4] based on retrieved tool output.\n"
    "4. If the uploaded documents do not contain the answer, state that clearly without guessing."
)

rag_agent = Agent(
    "openai:gpt-4o-mini",
    deps_type=AgentDeps,
    system_prompt=_SYSTEM_PROMPT,
    defer_model_check=True,
)
rag_agent.tool(search_chunks)
rag_agent.tool(get_document_overview)


async def stream_agent_response(
    user_message: str,
    deps: AgentDeps,
) -> AsyncGenerator[dict[str, Any], None]:
    """Stream text deltas and collected citations from the PydanticAI agent."""
    if not deps.settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY must be configured")

    # PydanticAI OpenAI provider reads OPENAI_API_KEY from environment
    os.environ.setdefault("OPENAI_API_KEY", deps.settings.openai_api_key)
    model_name = f"openai:{deps.settings.openai_chat_model}"

    async with rag_agent.run_stream(user_message, model=model_name, deps=deps) as result:
        async for chunk in result.stream_text(delta=True):
            if chunk:
                yield {"type": "token", "content": chunk}

    yield {"type": "citations", "citations": deps.collected_citations}
