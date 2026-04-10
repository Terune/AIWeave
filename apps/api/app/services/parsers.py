"""Document parsing helpers for source ingestion."""

from __future__ import annotations

from io import BytesIO

from PyPDF2 import PdfReader  # pyright: ignore[reportMissingImports]


def parse_pdf_pages(file_bytes: bytes) -> list[str]:
    """Extract text per page from a PDF payload."""
    reader = PdfReader(BytesIO(file_bytes))
    pages: list[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return pages


def parse_pdf(file_bytes: bytes) -> str:
    """Extract full text from PDF bytes."""
    return "\n\n".join(parse_pdf_pages(file_bytes)).strip()


def parse_markdown(file_bytes: bytes) -> str:
    """Decode markdown bytes as UTF-8 text."""
    return file_bytes.decode("utf-8", errors="replace")


def parse_text(file_bytes: bytes) -> str:
    """Decode plain text bytes as UTF-8 text."""
    return file_bytes.decode("utf-8", errors="replace")
