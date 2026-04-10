from __future__ import annotations

import hashlib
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
from app.models.domain import Draft, MainDocument, MainDocumentSection, MainDocumentSectionVersion, User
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


class ExportApiTests(unittest.TestCase):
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
            project_name="Alpha Research",
            owner_user_id=owner_id,
            project_id=project_id,
            main_document_id=main_document_id,
        )
        self.session.commit()
        return project.id

    def _seed_section_version(self, *, project_id: str, section_id: str, content_markdown: str, created_by_user_id: str) -> None:
        assert self.session is not None
        main_document = self.session.scalar(select(MainDocument).where(MainDocument.project_id == project_id))
        assert main_document is not None
        section = self.session.scalar(
            select(MainDocumentSection).where(
                MainDocumentSection.main_document_id == main_document.id,
                MainDocumentSection.section_id == section_id,
            )
        )
        assert section is not None

        self.session.add(
            MainDocumentSectionVersion(
                id="22000000-0000-0000-0000-000000000101",
                main_document_section_id=section.id,
                version_number=1,
                version_hash=hashlib.sha256(f"{section_id}:{content_markdown}".encode()).hexdigest()[:64],
                content_markdown=content_markdown,
                created_by_user_id=created_by_user_id,
            )
        )
        self.session.commit()

    def test_export_project_markdown_returns_attachment_with_compiled_sections(self) -> None:
        assert self.client is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        project_id = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        self._seed_section_version(
            project_id=project_id,
            section_id="overview",
            content_markdown="Overview body",
            created_by_user_id=owner_id,
        )

        response = self.client.get(
            f"/api/v1/projects/{project_id}/export?format=markdown",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/markdown", response.headers.get("content-type", ""))
        self.assertIn("attachment; filename=", response.headers.get("content-disposition", ""))
        self.assertIn("# Alpha Research", response.text)
        self.assertIn("## Overview", response.text)
        self.assertIn("Overview body", response.text)
        self.assertIn("## Background", response.text)

    def test_export_project_pdf_returns_not_implemented_for_mvp(self) -> None:
        assert self.client is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        project_id = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000002",
            main_document_id="20000000-0000-0000-0000-000000000002",
        )

        response = self.client.get(
            f"/api/v1/projects/{project_id}/export?format=pdf",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )

        self.assertEqual(response.status_code, 501)
        self.assertIn("PDF export is not enabled", response.json()["detail"])

    def test_export_draft_markdown_returns_attachment(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        project_id = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000003",
            main_document_id="20000000-0000-0000-0000-000000000003",
        )

        draft = Draft(
            id="50000000-0000-0000-0000-000000000003",
            project_id=project_id,
            author_user_id=owner_id,
            target_section_id="overview",
            content_markdown="# Draft Export\n\nBody",
            snapshot_hash=hashlib.sha256("draft".encode()).hexdigest()[:64],
            target_section_version_hash=None,
        )
        self.session.add(draft)
        self.session.commit()

        response = self.client.get(
            f"/api/v1/drafts/{draft.id}/export?format=markdown",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/markdown", response.headers.get("content-type", ""))
        self.assertIn("attachment; filename=", response.headers.get("content-disposition", ""))
        self.assertIn("# Draft Export", response.text)


if __name__ == "__main__":
    unittest.main()
