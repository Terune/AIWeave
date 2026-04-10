from __future__ import annotations

import asyncio
import os
import pathlib
import sys
import time
import unittest
from collections.abc import Generator

import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app
from app.models.domain import IngestionStatus, MainDocument, RetrievalConfig, SourceChunk, SourceDocument, SourceDocumentVersion, SourceKind, User
from app.services.domain_bootstrap import create_project_with_main_document
from app.services.embedding import FakeEmbeddingProvider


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


def make_token(*, user_id: str, email: str = "user@example.com", aud: str = "aiweave-api") -> str:
    now = int(time.time())
    payload = {
        "user_id": user_id,
        "email": email,
        "aud": aud,
        "exp": now + 300,
    }
    return jwt.encode(payload, TEST_ENV["INTERNAL_BACKEND_TOKEN_SECRET"], algorithm="HS256")


def _embed(text: str) -> str:
    provider = FakeEmbeddingProvider(dimension=16)
    embedding = asyncio.run(provider.embed(text))
    return "[" + ",".join(f"{value:.12f}" for value in embedding) + "]"


class AIApiTests(unittest.TestCase):
    _backup: dict[str, str] = {}
    session: Session | None = None
    _session_factory: sessionmaker[Session] | None = None
    client: TestClient | None = None
    app: FastAPI | None = None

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
        self._session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        self.session = self._session_factory()

        app = create_app()
        self.app = app

        def override_db() -> Generator[Session, None, None]:
            assert self.session is not None
            try:
                yield self.session
            finally:
                pass

        self.app.dependency_overrides[get_db_session] = override_db
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        if self.app is not None:
            self.app.dependency_overrides.clear()
        if self.session is not None:
            self.session.close()
        os.environ.clear()
        os.environ.update(self._backup)
        reset_settings_cache()

    def _seed_user(self, *, user_id: str, email: str, display_name: str) -> None:
        assert self.session is not None
        self.session.add(User(id=user_id, normalized_email=email, display_name=display_name))
        self.session.commit()

    def _seed_project(self, *, owner_id: str, project_id: str, main_document_id: str) -> str:
        assert self.session is not None
        project, _ = create_project_with_main_document(
            self.session,
            project_slug=f"project-{project_id[-6:]}",
            project_name=f"Project {project_id[-6:]}",
            owner_user_id=owner_id,
            project_id=project_id,
            main_document_id=main_document_id,
        )
        self.session.commit()
        return project.id

    def test_ai_settings_get_and_put(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000001"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        _project = self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000001")

        initial = self.client.get(
            f"/api/v1/projects/{project_id}/ai-settings",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )
        self.assertEqual(initial.status_code, 200)
        self.assertEqual(initial.json()["retrieval_config"], {"top_k": 8, "score_threshold": 0.0, "max_chunks": 12})

        updated = self.client.put(
            f"/api/v1/projects/{project_id}/ai-settings",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
            json={"top_k": 5, "score_threshold": 0.4, "max_chunks": 3, "model_key": "fake-model-x"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["retrieval_config"], {"top_k": 5, "score_threshold": 0.4, "max_chunks": 3})
        self.assertEqual(updated.json()["default_model"], "fake-model-x")

        stored_config = self.session.query(RetrievalConfig).filter(RetrievalConfig.project_id == project_id).one()
        self.assertEqual(stored_config.top_k, 5)
        self.assertEqual(float(stored_config.score_threshold), 0.4)
        self.assertEqual(stored_config.max_chunks, 3)

        main_doc = self.session.query(MainDocument).filter(MainDocument.project_id == project_id).one()
        self.assertEqual(main_doc.ask_ai_model_key, "fake-model-x")

    def test_ask_ai_returns_answer_with_citations(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000011"
        project_id = "10000000-0000-0000-0000-000000000011"
        source_id = "40000000-0000-0000-0000-000000000011"
        version_id = "41000000-0000-0000-0000-000000000011"
        self._seed_user(user_id=owner_id, email="owner2@example.com", display_name="Owner Two")
        self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000011")

        self.session.add(
            SourceDocument(
                id=source_id,
                project_id=project_id,
                title="evidence.txt",
                source_kind=SourceKind.txt,
                is_archived=False,
                created_by_user_id=owner_id,
            )
        )
        self.session.add(
            SourceDocumentVersion(
                id=version_id,
                source_document_id=source_id,
                version_number=1,
                storage_path="/tmp/evidence.txt",
                file_hash="hash-evidence",
                file_size_bytes=10,
                mime_type="text/plain",
                uploader_user_id=owner_id,
                ingest_status=IngestionStatus.ready,
            )
        )
        self.session.add(
            SourceChunk(
                id="42000000-0000-0000-0000-000000000011",
                source_document_version_id=version_id,
                chunk_id="chunk-0000",
                chunk_index=0,
                excerpt="AIWeave gives concise answers",
                content="AIWeave gives concise answers based on source chunks.",
                locator_metadata={"embedding_vector": _embed("What does AIWeave do?")},
            )
        )
        self.session.commit()

        response = self.client.post(
            f"/api/v1/projects/{project_id}/ask-ai",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner2@example.com')}"},
            json={"question": "What does AIWeave do?"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["answer"].startswith("[FAKE_LLM]"))
        self.assertGreaterEqual(len(payload["citations"]), 1)
        self.assertEqual(payload["citations"][0]["source_id"], source_id)
        self.assertEqual(payload["citations"][0]["chunk_id"], "chunk-0000")
        self.assertEqual(payload["citations"][0]["source_title"], "evidence.txt")

    def test_ask_ai_requires_project_membership(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000021"
        outsider_id = "00000000-0000-0000-0000-000000000022"
        project_id = "10000000-0000-0000-0000-000000000021"

        self._seed_user(user_id=owner_id, email="owner3@example.com", display_name="Owner Three")
        self._seed_user(user_id=outsider_id, email="outsider@example.com", display_name="Outsider")
        _project = self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000021")

        response = self.client.post(
            f"/api/v1/projects/{project_id}/ask-ai",
            headers={"Authorization": f"Bearer {make_token(user_id=outsider_id, email='outsider@example.com')}"},
            json={"question": "Should fail"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Project not found")


if __name__ == "__main__":
    unittest.main()
