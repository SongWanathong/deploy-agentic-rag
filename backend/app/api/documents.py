"""PDF upload, validation, Docling ingestion, and document listing endpoints."""

import logging
import os
import tempfile
from typing import Any
import asyncpg
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
import numpy as np

from app.config import Settings, get_settings
from app.db.connection import get_pool
from app.ingestion.chunker import chunk_pages
from app.ingestion.parser import parse_pdf_to_pages
from app.retrieval.embeddings import embed_texts
from app.security import get_current_session, verify_csrf

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

_READ_CHUNK_BYTES = 64 * 1024
_PDF_MAGIC = b"%PDF-"


@router.get("")
async def list_documents(
    session_id: str = Depends(get_current_session),
    pool: asyncpg.Pool = Depends(get_pool),
) -> dict[str, list[dict[str, Any]]]:
    """List documents owned by the authenticated session."""
    rows = await pool.fetch(
        """
        SELECT id, filename, page_count, status, created_at
        FROM documents
        WHERE session_id = $1
        ORDER BY created_at DESC
        """,
        session_id,
    )
    return {
        "documents": [
            {
                "id": str(row["id"]),
                "filename": str(row["filename"]),
                "page_count": int(row["page_count"]),
                "status": str(row["status"]),
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]
    }


@router.post("", dependencies=[Depends(verify_csrf)])
async def upload_document(
    file: UploadFile = File(...),
    session_id: str = Depends(get_current_session),
    pool: asyncpg.Pool = Depends(get_pool),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Validate, parse, chunk, embed, and store an uploaded PDF scoped to the session."""
    raw_name = file.filename or ""
    safe_filename = os.path.basename(raw_name).strip()
    if not safe_filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .pdf files are supported",
        )

    temp_path: str | None = None
    try:
        # Store outside web root using an unpredictable random filename
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            temp_path = tmp.name
            total_bytes = 0
            header_checked = False

            while True:
                chunk = await file.read(_READ_CHUNK_BYTES)
                if not chunk:
                    break
                if not header_checked:
                    if not chunk.startswith(_PDF_MAGIC):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Uploaded file is not a valid PDF document",
                        )
                    header_checked = True

                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="PDF exceeds the 10 MB size limit",
                    )
                tmp.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded PDF is empty",
            )

        # TODO(security): Integrate malware scanning in an isolated sandbox before parsing/storing.
        # TODO(security): Apply PDF Content Disarm & Reconstruction (CDR) to strip active content/scripts.

        parsed = await parse_pdf_to_pages(temp_path)
        chunks = chunk_pages(parsed.pages)
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No extractable text found in PDF",
            )

        vectors = await embed_texts([c.content for c in chunks], settings)

        async with pool.acquire() as conn:
            async with conn.transaction():
                doc_row = await conn.fetchrow(
                    """
                    INSERT INTO documents (session_id, filename, page_count, overview_md, status)
                    VALUES ($1, $2, $3, $4, 'ready')
                    RETURNING id
                    """,
                    session_id,
                    safe_filename,
                    len(parsed.pages),
                    parsed.overview_md,
                )
                doc_id = doc_row["id"]

                records = [
                    (
                        doc_id,
                        session_id,
                        chunk_item.page_number,
                        chunk_item.section_title,
                        chunk_item.content,
                        np.array(vec, dtype=np.float32),
                    )
                    for chunk_item, vec in zip(chunks, vectors)
                ]
                await conn.executemany(
                    """
                    INSERT INTO chunks (document_id, session_id, page_number, section_title, content, embedding)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    """,
                    records,
                )

        return {
            "document_id": str(doc_id),
            "filename": safe_filename,
            "page_count": len(parsed.pages),
            "chunk_count": len(chunks),
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Document ingestion failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process uploaded PDF",
        )
    finally:
        await file.close()
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                logger.warning("Failed to remove temporary upload file")
