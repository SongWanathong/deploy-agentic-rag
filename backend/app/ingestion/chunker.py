"""Section-aware Markdown chunking that retains page numbers and headings."""

from dataclasses import dataclass
from app.ingestion.parser import ParsedPage


@dataclass
class DocumentChunk:
    """Single chunk ready for embedding and PostgreSQL storage."""

    page_number: int
    section_title: str
    content: str


def _split_long_block(text: str, max_chars: int, overlap: int) -> list[str]:
    """Split an oversized block into overlapping windows."""
    if len(text) <= max_chars:
        return [text]

    slices: list[str] = []
    start = 0
    step = max(max_chars - overlap, 1)
    while start < len(text):
        end = min(start + max_chars, len(text))
        slices.append(text[start:end].strip())
        if end >= len(text):
            break
        start += step
    return [s for s in slices if s]


def chunk_pages(
    pages: list[ParsedPage],
    max_chars: int = 1200,
    overlap: int = 150,
) -> list[DocumentChunk]:
    """Group page paragraphs into bounded chunks while preserving section headers."""
    chunks: list[DocumentChunk] = []
    current_section = "Document Start"

    for page in pages:
        paragraphs = [p.strip() for p in page.markdown.split("\n\n") if p.strip()]
        buffer = ""

        for para in paragraphs:
            if para.startswith("#"):
                current_section = para.lstrip("#").strip()[:160] or current_section

            candidate = f"{buffer}\n\n{para}".strip() if buffer else para
            if len(candidate) <= max_chars:
                buffer = candidate
                continue

            if buffer:
                chunks.append(
                    DocumentChunk(
                        page_number=page.page_number,
                        section_title=current_section,
                        content=buffer,
                    )
                )
                buffer = ""

            if len(para) > max_chars:
                for piece in _split_long_block(para, max_chars, overlap):
                    chunks.append(
                        DocumentChunk(
                            page_number=page.page_number,
                            section_title=current_section,
                            content=piece,
                        )
                    )
            else:
                buffer = para

        if buffer:
            chunks.append(
                DocumentChunk(
                    page_number=page.page_number,
                    section_title=current_section,
                    content=buffer,
                )
            )

    return chunks
