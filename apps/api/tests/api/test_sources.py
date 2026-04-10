from __future__ import annotations

import hashlib
import os
import pathlib
import shutil
import sys
import tempfile
import time
import unittest
import uuid
from collections.abc import Generator
from unittest import mock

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
from app.models.domain import IngestionStatus, MembershipRole, ProjectMembership, SourceDocument, SourceDocumentVersion, SourceKind, User
from app.services.domain_bootstrap import create_project_with_main_document


BASE_TEST_ENV = {
    "API_ENV": "test",
    "API_HOST": "127.0.0.1",
    "API_PORT": "8000",
    "DATABASE_URL": "sqlite+pysqlite:///:memory:",
    "EMBEDDING_PROVIDER": "fake",
    "LLM_PROVIDER": "fake",
    "LLM_MODEL": "test-model",
    "INTERNAL_BACKEND_TOKEN_AUDIENCE": "aiweave-api",
    "INTERNAL_BACKEND_TOKEN_SECRET": "test-secret",
}


def make_token(*, user_id: str, email: str = "user@example.com", aud: str = "aiweave-api") -> str:
    now = int(time.time())
    payload = {
        "user_id": user_id,
        "email": email,
        "aud": aud,
        "exp": now + 300,
    }
    return jwt.encode(payload, BASE_TEST_ENV["INTERNAL_BACKEND_TOKEN_SECRET"], algorithm="HS256")


class SourcesApiTests(unittest.TestCase):
    _backup: dict[str, str] = {}
    _temp_storage_root: str | None = None
    session: Session | None = None
    _session_factory: sessionmaker[Session] | None = None
    client: TestClient | None = None
    app: FastAPI | None = None

    def setUp(self) -> None:
        self._backup = dict(os.environ)
        self._temp_storage_root = tempfile.mkdtemp(prefix="aiweave-test-storage-")

        test_env = dict(BASE_TEST_ENV)
        test_env["STORAGE_ROOT"] = self._temp_storage_root
        os.environ.update(test_env)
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
        if self._temp_storage_root is not None:
            shutil.rmtree(self._temp_storage_root, ignore_errors=True)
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

    def test_upload_creates_source_and_version_and_saves_file(self) -> None:
        assert self.client is not None
        assert self.session is not None
        assert self._temp_storage_root is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000001")

        source_id = "40000000-0000-0000-0000-000000000001"
        version_id = "41000000-0000-0000-0000-000000000001"
        pdf_bytes = b"%PDF-1.4 test file content"

        with mock.patch(
            "app.api.v1.sources.uuid.uuid4",
            side_effect=[uuid.UUID(source_id), uuid.UUID(version_id)],
        ):
            response = self.client.post(
                f"/api/v1/projects/{project_id}/sources",
                headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
                files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
            )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["source_id"], source_id)
        self.assertEqual(payload["version_id"], version_id)

        stored_source = self.session.get(SourceDocument, source_id)
        self.assertIsNotNone(stored_source)
        assert stored_source is not None
        self.assertEqual(stored_source.project_id, project_id)
        self.assertEqual(stored_source.source_kind, SourceKind.pdf)
        self.assertEqual(stored_source.title, "sample.pdf")

        stored_version = self.session.get(SourceDocumentVersion, version_id)
        self.assertIsNotNone(stored_version)
        assert stored_version is not None
        self.assertEqual(stored_version.source_document_id, source_id)
        self.assertEqual(stored_version.version_number, 1)
        self.assertEqual(stored_version.file_size_bytes, len(pdf_bytes))
        self.assertEqual(stored_version.file_hash, hashlib.sha256(pdf_bytes).hexdigest())
        self.assertEqual(stored_version.ingest_status, IngestionStatus.uploaded)

        expected_path = os.path.join(
            self._temp_storage_root,
            "projects",
            project_id,
            "sources",
            source_id,
            version_id,
            "sample.pdf",
        )
        self.assertEqual(payload["storage_path"], expected_path)
        self.assertEqual(stored_version.storage_path, expected_path)
        self.assertTrue(os.path.exists(expected_path))
        with open(expected_path, "rb") as file_handle:
            self.assertEqual(file_handle.read(), pdf_bytes)

    def test_invalid_file_type_rejected(self) -> None:
        assert self.client is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000001")

        response = self.client.post(
            f"/api/v1/projects/{project_id}/sources",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
            files={"file": ("image.png", b"not-a-supported-type", "image/png")},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Unsupported file type")

    def test_list_returns_only_requested_project_sources(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        project_a_id = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        project_b_id = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000002",
            main_document_id="20000000-0000-0000-0000-000000000002",
        )

        source_a = SourceDocument(
            id="40000000-0000-0000-0000-000000000001",
            project_id=project_a_id,
            title="project-a-notes.md",
            source_kind=SourceKind.md,
            created_by_user_id=owner_id,
        )
        source_b = SourceDocument(
            id="40000000-0000-0000-0000-000000000002",
            project_id=project_b_id,
            title="project-b-notes.md",
            source_kind=SourceKind.md,
            created_by_user_id=owner_id,
        )
        self.session.add_all([source_a, source_b])
        self.session.add_all(
            [
                SourceDocumentVersion(
                    id="41000000-0000-0000-0000-000000000001",
                    source_document_id=source_a.id,
                    version_number=1,
                    storage_path="/tmp/a/v1.md",
                    file_hash="a-hash",
                    file_size_bytes=12,
                    mime_type="text/markdown",
                    uploader_user_id=owner_id,
                ),
                SourceDocumentVersion(
                    id="41000000-0000-0000-0000-000000000002",
                    source_document_id=source_b.id,
                    version_number=1,
                    storage_path="/tmp/b/v1.md",
                    file_hash="b-hash",
                    file_size_bytes=34,
                    mime_type="text/markdown",
                    uploader_user_id=owner_id,
                ),
            ]
        )
        self.session.commit()

        response = self.client.get(
            f"/api/v1/projects/{project_a_id}/sources",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["project_id"], project_a_id)
        self.assertEqual(payload[0]["id"], source_a.id)
        self.assertEqual(payload[0]["ingest_status"], "uploaded")

    def test_archive_soft_deletes_source(self) -> None:
        assert self.client is not None
        assert self.session is not None
        assert self._temp_storage_root is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000001")

        source_id = "40000000-0000-0000-0000-000000000001"
        version_id = "41000000-0000-0000-0000-000000000001"
        source = SourceDocument(
            id=source_id,
            project_id=project_id,
            title="archive-me.txt",
            source_kind=SourceKind.txt,
            created_by_user_id=owner_id,
        )

        storage_dir = os.path.join(self._temp_storage_root, "projects", project_id, "sources", source_id, version_id)
        os.makedirs(storage_dir, exist_ok=True)
        storage_path = os.path.join(storage_dir, "archive-me.txt")
        with open(storage_path, "wb") as file_handle:
            file_handle.write(b"persist me")

        version = SourceDocumentVersion(
            id=version_id,
            source_document_id=source_id,
            version_number=1,
            storage_path=storage_path,
            file_hash="test-hash",
            file_size_bytes=10,
            mime_type="text/plain",
            uploader_user_id=owner_id,
        )
        self.session.add(source)
        self.session.add(version)
        self.session.commit()

        response = self.client.delete(
            f"/api/v1/sources/{source_id}",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )

        self.assertEqual(response.status_code, 204)
        self.session.refresh(source)
        self.assertTrue(source.is_archived)
        self.assertTrue(os.path.exists(storage_path))

    def test_upload_requires_project_membership(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        outsider_id = "00000000-0000-0000-0000-000000000002"
        project_id = "10000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_user(user_id=outsider_id, email="outsider@example.com", display_name="Outsider")
        self._seed_project(owner_id=owner_id, project_id=project_id, main_document_id="20000000-0000-0000-0000-000000000001")

        response = self.client.post(
            f"/api/v1/projects/{project_id}/sources",
            headers={"Authorization": f"Bearer {make_token(user_id=outsider_id, email='outsider@example.com')}"},
            files={"file": ("sample.txt", b"hello", "text/plain")},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Project not found")


if __name__ == "__main__":
    unittest.main()
