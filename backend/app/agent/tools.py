"""PydanticAI tools for hybrid chunk search and whole-document overview retrieval."""

from dataclasses import dataclass, field
from typing import Any
import asyncpg
from pydantic_ai import RunContext

from app.config import Settings
from app.retrieval.embeddings import embed_texts
from app.retrieval.hybrid_search import hybrid_search
from app.retrieval.reranker import rerank_chunks


@dataclass
class AgentDeps:
    """Dependencies injected into every PydanticAI run, strictly scoped to one session."""

    pool: asyncpg.Pool
    session_id: str
    settings: Settings
    collected_citations: list[dict[str, Any]] = field(default_factory=list)


async def search_chunks(ctx: RunContext[AgentDeps], query: str) -> str:
    """Search uploaded PDF chunks using Hybrid Search (vector + BM25) and FlashRank reranking.

    Use this tool for specific, technical, or comparison questions.
    """
    embeddings = await embed_texts([query], ctx.deps.settings)
    if not embeddings:
        return "No query embedding generated."

    candidates = await hybrid_search(
        pool=ctx.deps.pool,
        session_id=ctx.deps.session_id,
        query_text=query,
        query_embedding=embeddings[0],
        limit=20,
    )
    if not candidates:
        return "No matching chunks found in this session's documents."

    top_chunks = await rerank_chunks(query=query, chunks=candidates, top_n=5)
    formatted: list[str] = []
    seen_keys: set[tuple[int, str]] = {
        (c["page_number"], c["snippet"]) for c in ctx.deps.collected_citations
    }

    for chunk in top_chunks:
        page_no = chunk["page_number"]
        section = chunk.get("section_title") or "Section"
        snippet = chunk["content"][:220].replace("\n", " ").strip()
        key = (page_no, snippet)
        if key not in seen_keys:
            seen_keys.add(key)
            ctx.deps.collected_citations.append(
                {
                    "page_number": page_no,
                    "section_title": section,
                    "snippet": snippet,
                }
            )
        formatted.append(f"[p. {page_no} | {section}]\n{chunk['content']}")

    return "\n\n---\n\n".join(formatted)


async def get_document_overview(ctx: RunContext[AgentDeps]) -> str:
    """Fetch document metadata, outline headings, and opening section for broad questions.

    Use this tool for overview questions such as 'What is this paper about?' or summaries.
    """
    rows = await ctx.deps.pool.fetch(
        """
        SELECT filename, page_count, overview_md
        FROM documents
        WHERE session_id = $1
        ORDER BY created_at DESC
        """,
        ctx.deps.session_id,
    )
    if not rows:
        return "No documents have been uploaded in this session yet."

    sections: list[str] = []
    for row in rows:
        sections.append(
            f"# {row['filename']} ({row['page_count']} pages)\n\n{row['overview_md']}"
        )
        ctx.deps.collected_citations.append(
            {
                "page_number": 1,
                "section_title": f"Overview: {row['filename']}",
                "snippet": str(row["overview_md"])[:220].replace("\n", " ").strip(),
            }
        )
    return "\n\n===\n\n".join(sections)
