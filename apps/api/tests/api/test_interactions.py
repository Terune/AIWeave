from __future__ import annotations

import os
import pathlib
import sys
import time
import unittest
from collections.abc import Generator

import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app
from app.models.domain import InteractionMessageRole, PrivateInteractionMessage, PrivateInteractionThread, User
from app.services.domain_bootstrap import create_project_with_main_document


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


class InteractionsApiTests(unittest.TestCase):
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
        self.session.add(
            User(
                id=user_id,
                normalized_email=email,
                display_name=display_name,
            )
        )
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

    def test_create_interaction_thread_with_quoted_snippet_creates_first_message(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        seeded_project_id = self._seed_project(
            owner_id=owner_id,
            project_id=project_id,
            main_document_id="20000000-0000-0000-0000-000000000001",
        )

        quoted_text = "Key finding from page 3"
        quoted_locator = {"source_id": "src-1", "chunk_id": "chunk-42", "page": 3}
        response = self.client.post(
            f"/api/v1/projects/{seeded_project_id}/interactions",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
            json={
                "target_section_id": "overview",
                "quoted_snippet_text": quoted_text,
                "quoted_snippet_locator": quoted_locator,
            },
        )

        self.assertEqual(response.status_code, 201)
        thread_id = response.json()["thread_id"]

        thread = self.session.get(PrivateInteractionThread, thread_id)
        self.assertIsNotNone(thread)
        assert thread is not None
        self.assertEqual(thread.project_id, seeded_project_id)
        self.assertEqual(thread.user_id, owner_id)
        self.assertEqual(thread.target_section_id, "overview")
        self.assertEqual(thread.quoted_snippet_text, quoted_text)
        self.assertEqual(thread.quoted_snippet_locator, quoted_locator)

        messages = self.session.scalars(
            select(PrivateInteractionMessage)
            .where(PrivateInteractionMessage.thread_id == thread_id)
            .order_by(PrivateInteractionMessage.created_at.asc())
        ).all()
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].role, InteractionMessageRole.user)
        self.assertEqual(messages[0].content, quoted_text)


if __name__ == "__main__":
    unittest.main()
