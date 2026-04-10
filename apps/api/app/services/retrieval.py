"""Retrieval helpers for Ask AI workflows."""

from __future__ import annotations

import asyncio
import math
from typing import TypedDict, cast

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.domain import IngestionStatus, RetrievalConfig, SourceChunk, SourceDocument, SourceDocumentVersion
from app.services.embedding import FakeEmbeddingProvider


class RetrievedChunk(TypedDict):
    chunk_id: str
    content: str
    excerpt: str
    source_title: str
    source_id: str
    similarity_score: float


def _parse_embedding_vector(raw_vector: str | None) -> list[float] | None:
    if not raw_vector:
        return None
    stripped = raw_vector.strip()
    if not stripped.startswith("[") or not stripped.endswith("]"):
        return None
    body = stripped[1:-1].strip()
    if not body:
        return []
    return [float(value.strip()) for value in body.split(",")]


def _extract_embedding_vector(locator_metadata: object) -> str | None:
    if not isinstance(locator_metadata, dict):
        return None
    raw = locator_metadata.get("embedding_vector")
    if not isinstance(raw, str):
        return None
    return raw


def _l2_distance(vector_a: list[float], vector_b: list[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(vector_a, vector_b, strict=False)))


def _similarity_from_l2(distance: float) -> float:
    return 1.0 / (1.0 + distance)


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.12f}" for value in vector) + "]"


def retrieve_relevant_chunks(project_id: str, query: str, db: Session) -> list[RetrievedChunk]:
    retrieval_config = db.scalar(select(RetrievalConfig).where(RetrievalConfig.project_id == project_id))

    top_k = retrieval_config.top_k if retrieval_config is not None else 8
    score_threshold = float(retrieval_config.score_threshold) if retrieval_config is not None else 0.0

    settings = get_settings()
    embedding_provider = FakeEmbeddingProvider(dimension=settings.fake_embedding_dimension)
    query_embedding = asyncio.run(embedding_provider.embed(query))

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        rows = db.execute(
            text(
                """
                SELECT
                    sc.chunk_id AS chunk_id,
                    sc.content AS content,
                    sc.excerpt AS excerpt,
                    sd.title AS source_title,
                    sd.id AS source_id,
                    (CAST((sc.locator_metadata ->> 'embedding_vector') AS vector) <=> CAST(:query_vector AS vector)) AS l2_distance
                FROM source_chunks AS sc
                JOIN source_document_versions AS sdv ON sdv.id = sc.source_document_version_id
                JOIN source_documents AS sd ON sd.id = sdv.source_document_id
                WHERE sd.project_id = :project_id
                  AND sd.is_archived = false
                  AND sdv.ingest_status = 'ready'
                  AND (sc.locator_metadata ->> 'embedding_vector') IS NOT NULL
                ORDER BY l2_distance ASC
                LIMIT :top_k
                """
            ),
            {
                "project_id": project_id,
                "query_vector": _vector_literal(query_embedding),
                "top_k": top_k,
            },
        ).mappings().all()

        chunk_results: list[RetrievedChunk] = []
        for row in rows:
            similarity_score = _similarity_from_l2(float(row["l2_distance"]))
            if similarity_score < score_threshold:
                continue
            chunk_results.append(
                {
                    "chunk_id": str(row["chunk_id"]),
                    "content": str(row["content"]),
                    "excerpt": str(row["excerpt"]),
                    "source_title": str(row["source_title"]),
                    "source_id": str(row["source_id"]),
                    "similarity_score": similarity_score,
                }
            )

        return chunk_results

    rows = db.execute(
        select(
            SourceChunk.chunk_id,
            SourceChunk.content,
            SourceChunk.excerpt,
            SourceChunk.locator_metadata,
            SourceDocument.title.label("source_title"),
            SourceDocument.id.label("source_id"),
        )
        .join(SourceDocumentVersion, SourceDocumentVersion.id == SourceChunk.source_document_version_id)
        .join(SourceDocument, SourceDocument.id == SourceDocumentVersion.source_document_id)
        .where(
            SourceDocument.project_id == project_id,
            SourceDocument.is_archived.is_(False),
            SourceDocumentVersion.ingest_status == IngestionStatus.ready,
        )
    ).all()

    scored_chunks: list[RetrievedChunk] = []
    for row in rows:
        embedding_vector = _extract_embedding_vector(cast(object, row.locator_metadata))
        embedding = _parse_embedding_vector(embedding_vector)
        if embedding is None:
            continue
        distance = _l2_distance(query_embedding, embedding)
        similarity_score = _similarity_from_l2(distance)
        if similarity_score < score_threshold:
            continue
        scored_chunks.append(
            {
                "chunk_id": str(row.chunk_id),
                "content": str(row.content),
                "excerpt": str(row.excerpt),
                "source_title": str(row.source_title),
                "source_id": str(row.source_id),
                "similarity_score": similarity_score,
            }
        )

    scored_chunks.sort(key=lambda chunk: float(chunk["similarity_score"]), reverse=True)
    return scored_chunks[:top_k]
