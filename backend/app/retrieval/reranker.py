"""Local cross-encoder reranking with FlashRank."""

import asyncio
from functools import lru_cache
from typing import Any
from flashrank import Ranker, RerankRequest


@lru_cache
def _get_ranker() -> Ranker:
    """Cache the FlashRank cross-encoder instance across requests."""
    return Ranker(model_name="ms-marco-MiniLM-L-12-v2")


def _rerank_sync(query: str, chunks: list[dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    """Score retrieved chunks synchronously in a worker thread."""
    if not chunks:
        return []
    ranker = _get_ranker()
    passages = [
        {"id": idx, "text": chunk["content"], "meta": chunk}
        for idx, chunk in enumerate(chunks)
    ]
    results = ranker.rerank(RerankRequest(query=query, passages=passages))
    reranked: list[dict[str, Any]] = []
    for item in results[:top_n]:
        meta = dict(item["meta"])
        meta["rerank_score"] = float(item["score"])
        reranked.append(meta)
    return reranked


async def rerank_chunks(
    query: str,
    chunks: list[dict[str, Any]],
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """Rerank candidate chunks using FlashRank and return the top-N matches."""
    return await asyncio.to_thread(_rerank_sync, query, chunks, top_n)
