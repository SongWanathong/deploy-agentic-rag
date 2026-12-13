"""PDF parsing using Docling to preserve headings, tables, and page numbers."""

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from docling.document_converter import DocumentConverter


@dataclass
class ParsedPage:
    """Markdown content extracted for a single PDF page."""

    page_number: int
    markdown: str


@dataclass
class ParsedDocument:
    """Structured parse output with page-level Markdown and a document overview."""

    pages: list[ParsedPage]
    overview_md: str


def _extract_sync(file_path: str) -> ParsedDocument:
    """Run Docling conversion synchronously (executed in a worker thread)."""
    converter = DocumentConverter()
    result = converter.convert(file_path)
    doc = result.document

    page_lines: dict[int, list[str]] = defaultdict(list)
    headings: list[str] = []

    for item, level in doc.iterate_items():
        text = getattr(item, "text", None)
        if not text:
            continue
        cleaned = text.strip()
        if not cleaned:
            continue

        prov = getattr(item, "prov", None) or []
        page_no = prov[0].page_no if prov else 1
        label = str(getattr(item, "label", "")).lower()

        if "header" in label or "title" in label:
            prefix = "#" * min(max(level, 1), 4)
            line = f"{prefix} {cleaned}"
            headings.append(f"- [p. {page_no}] {cleaned}")
        else:
            line = cleaned

        page_lines[page_no].append(line)

    if not page_lines:
        full_md = doc.export_to_markdown().strip()
        pages = [ParsedPage(page_number=1, markdown=full_md)] if full_md else []
    else:
        pages = [
            ParsedPage(page_number=pno, markdown="\n\n".join(lines))
            for pno, lines in sorted(page_lines.items())
        ]

    intro_snippet = pages[0].markdown[:1500] if pages else ""
    heading_block = "\n".join(headings[:30])
    overview_parts = [
        f"Total pages: {len(pages)}",
        "## Outline\n" + heading_block if heading_block else "",
        "## Opening Section\n" + intro_snippet if intro_snippet else "",
    ]
    overview_md = "\n\n".join(part for part in overview_parts if part)
    return ParsedDocument(pages=pages, overview_md=overview_md)


async def parse_pdf_to_pages(file_path: str) -> ParsedDocument:
    """Convert a local PDF file into per-page Markdown and an overview summary."""
    return await asyncio.to_thread(_extract_sync, file_path)
