from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.db.base import Base
from app.models.domain import IngestionStatus, Project, SourceChunk, SourceDocument, SourceDocumentVersion, SourceKind, User
from app.services.chunking import chunk_text
from app.services.ingestion import process_document
from app.services.parsers import parse_pdf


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


class IngestionServiceTests(unittest.TestCase):
    _backup: dict[str, str] = {}
    session: Session | None = None

    def setUp(self) -> None:
        self._backup = dict(os.environ)
        os.environ.update(TEST_ENV)
        reset_settings_cache()

        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        self.session = factory()

    def tearDown(self) -> None:
        if self.session is not None:
            self.session.close()
        os.environ.clear()
        os.environ.update(self._backup)
        reset_settings_cache()

    def _seed_source_version(self, *, storage_path: str, mime_type: str, file_size_bytes: int) -> SourceDocumentVersion:
        assert self.session is not None
        user = User(
            id="00000000-0000-0000-0000-000000000001",
            normalized_email="owner@example.com",
            display_name="Owner",
        )
        project = Project(
            id="10000000-0000-0000-0000-000000000001",
            slug="alpha-research",
            name="Alpha Research",
            created_by_user_id=user.id,
        )
        source = SourceDocument(
            id="40000000-0000-0000-0000-000000000001",
            project_id=project.id,
            title="source",
            source_kind=SourceKind.txt,
            created_by_user_id=user.id,
        )
        version = SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000001",
            source_document_id=source.id,
            version_number=1,
            storage_path=storage_path,
            file_hash="sha256:test",
            file_size_bytes=file_size_bytes,
            mime_type=mime_type,
            uploader_user_id=user.id,
        )

        self.session.add_all([user, project, source, version])
        self.session.commit()
        return version

    @mock.patch("app.services.parsers.PdfReader")
    def test_parse_pdf_extracts_text(self, mock_pdf_reader: mock.Mock) -> None:
        page_a = mock.Mock()
        page_a.extract_text.return_value = "First page text"
        page_b = mock.Mock()
        page_b.extract_text.return_value = "Second page text"
        mock_pdf_reader.return_value.pages = [page_a, page_b]

        extracted = parse_pdf(b"%PDF-1.4 fake bytes")

        self.assertIn("First page text", extracted)
        self.assertIn("Second page text", extracted)

    def test_chunk_text_creates_chunks_with_overlap(self) -> None:
        chunks = chunk_text("abcdefghijklmnopqrstuvwxyz", chunk_size=10, overlap=2)
        first_content = str(chunks[0]["content"])
        second_content = str(chunks[1]["content"])

        self.assertEqual(chunks[0]["chunk_id"], "chunk-0000")
        self.assertEqual(chunks[1]["chunk_id"], "chunk-0001")
        self.assertEqual(first_content, "abcdefghij")
        self.assertEqual(second_content, "ijklmnopqr")
        self.assertEqual(first_content[-2:], second_content[:2])
        self.assertEqual(chunks[0]["excerpt"], "abcdefghij")

    def test_full_ingestion_pipeline_updates_status_and_saves_chunks(self) -> None:
        assert self.session is not None
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            temp_file.write(b"hello world " * 80)
            temp_path = temp_file.name

        try:
            version = self._seed_source_version(
                storage_path=temp_path,
                mime_type="text/plain",
                file_size_bytes=os.path.getsize(temp_path),
            )

            with mock.patch("app.services.ingestion.FakeEmbeddingProvider") as mock_provider:
                mock_provider.return_value.embed = mock.AsyncMock(return_value=[0.0] * 16)

                process_document(version.id, self.session)

                self.assertGreater(mock_provider.return_value.embed.await_count, 0)

            refreshed_version = self.session.get(SourceDocumentVersion, version.id)
            self.assertIsNotNone(refreshed_version)
            assert refreshed_version is not None
            self.assertEqual(refreshed_version.ingest_status, IngestionStatus.ready)

            persisted_chunks = self.session.query(SourceChunk).filter(SourceChunk.source_document_version_id == version.id).all()
            self.assertGreater(len(persisted_chunks), 0)
            self.assertEqual(persisted_chunks[0].chunk_id, "chunk-0000")
            self.assertIsNotNone(persisted_chunks[0].locator_metadata)
            assert persisted_chunks[0].locator_metadata is not None
            self.assertIn("embedding_vector", persisted_chunks[0].locator_metadata)
        finally:
            os.unlink(temp_path)

    def test_failed_ingestion_sets_failed_status(self) -> None:
        assert self.session is not None
        version = self._seed_source_version(
            storage_path="/tmp/nonexistent.txt",
            mime_type="text/plain",
            file_size_bytes=(50 * 1024 * 1024) + 1,
        )

        with self.assertRaises(ValueError):
            process_document(version.id, self.session)

        refreshed_version = self.session.get(SourceDocumentVersion, version.id)
        self.assertIsNotNone(refreshed_version)
        assert refreshed_version is not None
        self.assertEqual(refreshed_version.ingest_status, IngestionStatus.failed)


if __name__ == "__main__":
    unittest.main()
