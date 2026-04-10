from __future__ import annotations

import asyncio
import os
import pathlib
import sys
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.db.base import Base
from app.models.domain import IngestionStatus, MainDocument, Project, RetrievalConfig, SourceChunk, SourceDocument, SourceDocumentVersion, SourceKind, User
from app.services.embedding import FakeEmbeddingProvider
from app.services.retrieval import retrieve_relevant_chunks


TEST_ENV = {
    "API_ENV": "test",
    "API_HOST": "127.0.0.1",
    "API_PORT": "8000",
    "DATABASE_URL": "sqlite+pysqlite:///:memory:",
    "EMBEDDING_PROVIDER": "fake",
    "LLM_PROVIDER": "fake",
    "LLM_MODEL": "test-model",
    "INTERNAL_BACKEND_TOKEN_AUDIENCE": "aiweave-api",
    "INTERNAL_BACKEND_TOKEN_SECRET": "test-secret",
    "STORAGE_ROOT": "./tmp-storage",
    "FAKE_EMBEDDING_DIMENSION": "16",
}


def _embed(text: str) -> str:
    provider = FakeEmbeddingProvider(dimension=16)
    embedding = asyncio.run(provider.embed(text))
    return "[" + ",".join(f"{value:.12f}" for value in embedding) + "]"


def _seed_project_graph(session: Session) -> tuple[str, str, str]:
    user_id = "00000000-0000-0000-0000-000000000001"
    project_id = "10000000-0000-0000-0000-000000000001"
    main_document_id = "20000000-0000-0000-0000-000000000001"
    user = User(id=user_id, normalized_email="owner@example.com", display_name="Owner")
    project = Project(id=project_id, slug="alpha-research", name="Alpha Research", created_by_user_id=user_id)
    main_document = MainDocument(id=main_document_id, project_id=project_id)
    session.add_all([user, project, main_document])
    session.commit()
    return user_id, project_id, main_document_id


def _make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return factory()


class RetrievalServiceTests(unittest.TestCase):
    _backup: dict[str, str] = {}
    session: Session | None = None

    def setUp(self) -> None:
        self._backup = dict(os.environ)
        os.environ.update(TEST_ENV)
        reset_settings_cache()
        self.session = _make_session()

    def tearDown(self) -> None:
        if self.session is not None:
            self.session.close()
        os.environ.clear()
        os.environ.update(self._backup)
        reset_settings_cache()

    def test_retrieval_returns_only_ready_chunks_from_non_archived_sources(self) -> None:
        assert self.session is not None
        user_id, project_id, main_document_id = _seed_project_graph(self.session)
        self.session.add(
            RetrievalConfig(
                id="30000000-0000-0000-0000-000000000001",
                project_id=project_id,
                main_document_id=main_document_id,
                top_k=8,
                score_threshold=0,
                max_chunks=12,
                updated_by_user_id=user_id,
            )
        )

        ready_source = SourceDocument(
            id="40000000-0000-0000-0000-000000000001",
            project_id=project_id,
            title="ready-source",
            source_kind=SourceKind.txt,
            is_archived=False,
            created_by_user_id=user_id,
        )
        archived_source = SourceDocument(
            id="40000000-0000-0000-0000-000000000002",
            project_id=project_id,
            title="archived-source",
            source_kind=SourceKind.txt,
            is_archived=True,
            created_by_user_id=user_id,
        )
        processing_source = SourceDocument(
            id="40000000-0000-0000-0000-000000000003",
            project_id=project_id,
            title="processing-source",
            source_kind=SourceKind.txt,
            is_archived=False,
            created_by_user_id=user_id,
        )
        self.session.add_all([ready_source, archived_source, processing_source])

        ready_version = SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000001",
            source_document_id=ready_source.id,
            version_number=1,
            storage_path="/tmp/ready.txt",
            file_hash="hash-ready",
            file_size_bytes=10,
            mime_type="text/plain",
            uploader_user_id=user_id,
            ingest_status=IngestionStatus.ready,
        )
        archived_version = SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000002",
            source_document_id=archived_source.id,
            version_number=1,
            storage_path="/tmp/archived.txt",
            file_hash="hash-archived",
            file_size_bytes=10,
            mime_type="text/plain",
            uploader_user_id=user_id,
            ingest_status=IngestionStatus.ready,
        )
        processing_version = SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000003",
            source_document_id=processing_source.id,
            version_number=1,
            storage_path="/tmp/processing.txt",
            file_hash="hash-processing",
            file_size_bytes=10,
            mime_type="text/plain",
            uploader_user_id=user_id,
            ingest_status=IngestionStatus.parsing,
        )
        self.session.add_all([ready_version, archived_version, processing_version])

        self.session.add_all(
            [
                SourceChunk(
                    id="42000000-0000-0000-0000-000000000001",
                    source_document_version_id=ready_version.id,
                    chunk_id="chunk-ready",
                    chunk_index=0,
                    excerpt="ready excerpt",
                    content="ready content",
                    locator_metadata={"embedding_vector": _embed("question")},
                ),
                SourceChunk(
                    id="42000000-0000-0000-0000-000000000002",
                    source_document_version_id=archived_version.id,
                    chunk_id="chunk-archived",
                    chunk_index=0,
                    excerpt="archived excerpt",
                    content="archived content",
                    locator_metadata={"embedding_vector": _embed("question")},
                ),
                SourceChunk(
                    id="42000000-0000-0000-0000-000000000003",
                    source_document_version_id=processing_version.id,
                    chunk_id="chunk-processing",
                    chunk_index=0,
                    excerpt="processing excerpt",
                    content="processing content",
                    locator_metadata={"embedding_vector": _embed("question")},
                ),
            ]
        )
        self.session.commit()

        chunks = retrieve_relevant_chunks(project_id=project_id, query="question", db=self.session)

        self.assertEqual([chunk["chunk_id"] for chunk in chunks], ["chunk-ready"])

    def test_retrieval_respects_score_threshold(self) -> None:
        assert self.session is not None
        user_id, project_id, main_document_id = _seed_project_graph(self.session)
        self.session.add(
            RetrievalConfig(
                id="30000000-0000-0000-0000-000000000002",
                project_id=project_id,
                main_document_id=main_document_id,
                top_k=8,
                score_threshold=0.6,
                max_chunks=12,
                updated_by_user_id=user_id,
            )
        )

        source = SourceDocument(
            id="40000000-0000-0000-0000-000000000010",
            project_id=project_id,
            title="threshold-source",
            source_kind=SourceKind.txt,
            is_archived=False,
            created_by_user_id=user_id,
        )
        version = SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000010",
            source_document_id=source.id,
            version_number=1,
            storage_path="/tmp/threshold.txt",
            file_hash="hash-threshold",
            file_size_bytes=10,
            mime_type="text/plain",
            uploader_user_id=user_id,
            ingest_status=IngestionStatus.ready,
        )
        self.session.add_all([source, version])

        self.session.add_all(
            [
                SourceChunk(
                    id="42000000-0000-0000-0000-000000000010",
                    source_document_version_id=version.id,
                    chunk_id="chunk-near",
                    chunk_index=0,
                    excerpt="near excerpt",
                    content="near content",
                    locator_metadata={"embedding_vector": _embed("alpha question")},
                ),
                SourceChunk(
                    id="42000000-0000-0000-0000-000000000011",
                    source_document_version_id=version.id,
                    chunk_id="chunk-far",
                    chunk_index=1,
                    excerpt="far excerpt",
                    content="far content",
                    locator_metadata={"embedding_vector": _embed("zzzzzzzz unrelated")},
                ),
            ]
        )
        self.session.commit()

        chunks = retrieve_relevant_chunks(project_id=project_id, query="alpha question", db=self.session)

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["chunk_id"], "chunk-near")
        self.assertGreaterEqual(float(chunks[0]["similarity_score"]), 0.6)


if __name__ == "__main__":
    unittest.main()
