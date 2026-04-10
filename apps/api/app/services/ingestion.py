"""Source-document ingestion pipeline."""

from __future__ import annotations

import asyncio

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.domain import IngestionStatus, SourceChunk, SourceDocumentVersion
from app.services.chunking import chunk_text
from app.services.embedding import FakeEmbeddingProvider
from app.services.parsers import parse_markdown, parse_pdf_pages, parse_text
from app.services.storage import read_file

MAX_INGEST_FILE_BYTES = 50 * 1024 * 1024


def _to_vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.12f}" for value in vector) + "]"


def _parse_by_mime_type(*, file_bytes: bytes, mime_type: str, storage_path: str) -> tuple[str, list[str] | None]:
    normalized = mime_type.lower()

    if normalized == "application/pdf" or storage_path.lower().endswith(".pdf"):
        pages = parse_pdf_pages(file_bytes)
        text = "\n\n".join(pages).strip()
        return text, pages

    if normalized in {"text/markdown", "text/x-markdown", "text/md"} or storage_path.lower().endswith(".md"):
        return parse_markdown(file_bytes), None

    if normalized.startswith("text/plain") or storage_path.lower().endswith(".txt"):
        return parse_text(file_bytes), None

    raise ValueError(f"Unsupported mime_type for ingestion: {mime_type}")


def _locate_pdf_chunk_page(*, chunk_content: str, pdf_pages: list[str], search_start_index: int) -> int | None:
    if not pdf_pages:
        return None

    snippet = chunk_content.strip()[:80]
    if not snippet:
        return None

    for page_index in range(search_start_index, len(pdf_pages)):
        if snippet in pdf_pages[page_index]:
            return page_index

    for page_index in range(0, search_start_index):
        if snippet in pdf_pages[page_index]:
            return page_index

    return None


def process_document(source_version_id: str, db: Session) -> None:
    version = db.get(SourceDocumentVersion, source_version_id)
    if version is None:
        raise ValueError("Source document version not found")

    try:
        version.ingest_status = IngestionStatus.parsing
        db.add(version)
        db.commit()

        if version.file_size_bytes > MAX_INGEST_FILE_BYTES:
            raise ValueError("File size exceeds 50MB ingestion limit")

        file_bytes = read_file(version.storage_path)
        if len(file_bytes) > MAX_INGEST_FILE_BYTES:
            raise ValueError("File size exceeds 50MB ingestion limit")

        parsed_text, pdf_pages = _parse_by_mime_type(
            file_bytes=file_bytes,
            mime_type=version.mime_type,
            storage_path=version.storage_path,
        )

        version.ingest_status = IngestionStatus.chunked
        db.add(version)
        db.commit()

        chunks = chunk_text(parsed_text)

        provider = FakeEmbeddingProvider()

        async def _embed_all() -> list[list[float]]:
            return await asyncio.gather(*(provider.embed(str(chunk["content"])) for chunk in chunks))

        embeddings = asyncio.run(_embed_all())
        _ = embeddings

        db.execute(delete(SourceChunk).where(SourceChunk.source_document_version_id == version.id))

        current_page_index = 0
        for chunk in chunks:
            locator_metadata: dict[str, int | str] = {}
            if pdf_pages is not None:
                located_page = _locate_pdf_chunk_page(
                    chunk_content=str(chunk["content"]),
                    pdf_pages=pdf_pages,
                    search_start_index=current_page_index,
                )
                if located_page is not None:
                    current_page_index = located_page
                    locator_metadata["page"] = located_page + 1

            locator_metadata["embedding_vector"] = _to_vector_literal(embeddings[int(chunk["chunk_index"])])

            db.add(
                SourceChunk(
                    source_document_version_id=version.id,
                    chunk_id=str(chunk["chunk_id"]),
                    chunk_index=int(chunk["chunk_index"]),
                    content=str(chunk["content"]),
                    excerpt=str(chunk["excerpt"]),
                    locator_metadata=locator_metadata,
                )
            )

        version.ingest_status = IngestionStatus.ready
        db.add(version)
        db.commit()
    except Exception:
        db.rollback()
        failed_version = db.get(SourceDocumentVersion, source_version_id)
        if failed_version is not None:
            failed_version.ingest_status = IngestionStatus.failed
            db.add(failed_version)
            db.commit()
        raise


def get_latest_source_version_id(*, source_id: str, db: Session) -> str | None:
    latest_version = db.scalar(
        select(SourceDocumentVersion)
        .where(SourceDocumentVersion.source_document_id == source_id)
        .order_by(SourceDocumentVersion.version_number.desc())
        .limit(1)
    )
    if latest_version is None:
        return None
    return latest_version.id
