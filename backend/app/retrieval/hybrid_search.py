"""Hybrid Search combining pgvector cosine similarity and PostgreSQL BM25 via RRF."""

from typing import Any
import asyncpg
import numpy as np


_HYBRID_RRF_SQL = """
WITH vector_ranked AS (
    SELECT
        id,
        document_id,
        page_number,
        section_title,
        content,
        ROW_NUMBER() OVER (ORDER BY embedding <=> $2::vector) AS v_rank
    FROM chunks
    WHERE session_id = $1
      AND embedding IS NOT NULL
    ORDER BY embedding <=> $2::vector
    LIMIT $4
),
keyword_ranked AS (
    SELECT
        id,
        document_id,
        page_number,
        section_title,
        content,
        ROW_NUMBER() OVER (
            ORDER BY ts_rank_cd(tsv, plainto_tsquery('english', $3)) DESC
        ) AS k_rank
    FROM chunks
    WHERE session_id = $1
      AND tsv @@ plainto_tsquery('english', $3)
    ORDER BY ts_rank_cd(tsv, plainto_tsquery('english', $3)) DESC
    LIMIT $4
),
combined AS (
    SELECT
        COALESCE(v.id, k.id) AS id,
        COALESCE(v.document_id, k.document_id) AS document_id,
        COALESCE(v.page_number, k.page_number) AS page_number,
        COALESCE(v.section_title, k.section_title) AS section_title,
        COALESCE(v.content, k.content) AS content,
        COALESCE(1.0 / (60.0 + v.v_rank), 0.0) + COALESCE(1.0 / (60.0 + k.k_rank), 0.0) AS rrf_score
    FROM vector_ranked v
    FULL OUTER JOIN keyword_ranked k ON v.id = k.id
)
SELECT id, document_id, page_number, section_title, content, rrf_score
FROM combined
ORDER BY rrf_score DESC
LIMIT $4;
"""


async def hybrid_search(
    pool: asyncpg.Pool,
    session_id: str,
    query_text: str,
    query_embedding: list[float],
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Run parameterized RRF hybrid search strictly scoped to session_id."""
    vec = np.array(query_embedding, dtype=np.float32)
    rows = await pool.fetch(
        _HYBRID_RRF_SQL,
        session_id,
        vec,
        query_text,
        limit,
    )
    return [
        {
            "id": str(row["id"]),
            "document_id": str(row["document_id"]),
            "page_number": int(row["page_number"]),
            "section_title": str(row["section_title"]),
            "content": str(row["content"]),
            "score": float(row["rrf_score"]),
        }
        for row in rows
    ]
