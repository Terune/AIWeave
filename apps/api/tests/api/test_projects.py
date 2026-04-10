from __future__ import annotations

import os
import pathlib
import sys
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
from app.models.domain import MainDocument, MainDocumentSection, MembershipRole, PREDEFINED_MAIN_DOCUMENT_SECTIONS, ProjectMembership, User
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


class ProjectsApiTests(unittest.TestCase):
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

    def test_create_project_creates_main_document_with_five_sections(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")

        with (
            mock.patch(
                "app.api.v1.projects.uuid.uuid4",
                side_effect=[uuid.UUID("a0000000-0000-0000-0000-000000000001")],
            ),
            mock.patch(
                "app.services.domain_bootstrap.uuid.uuid4",
                side_effect=[
                    uuid.UUID("10000000-0000-0000-0000-000000000001"),
                    uuid.UUID("11000000-0000-0000-0000-000000000001"),
                    uuid.UUID("20000000-0000-0000-0000-000000000001"),
                    uuid.UUID("21000000-0000-0000-0000-000000000001"),
                    uuid.UUID("21000000-0000-0000-0000-000000000002"),
                    uuid.UUID("21000000-0000-0000-0000-000000000003"),
                    uuid.UUID("21000000-0000-0000-0000-000000000004"),
                    uuid.UUID("21000000-0000-0000-0000-000000000005"),
                    uuid.UUID("21000000-0000-0000-0000-000000000006"),
                    uuid.UUID("21000000-0000-0000-0000-000000000007"),
                    uuid.UUID("21000000-0000-0000-0000-000000000008"),
                    uuid.UUID("21000000-0000-0000-0000-000000000009"),
                    uuid.UUID("21000000-0000-0000-0000-000000000010"),
                    uuid.UUID("21000000-0000-0000-0000-000000000011"),
                    uuid.UUID("21000000-0000-0000-0000-000000000012"),
                ],
            ),
        ):
            response = self.client.post(
                "/api/v1/projects",
                headers={"Authorization": f"Bearer {make_token(user_id=owner_id)}"},
                json={"name": "Alpha Research"},
            )

        self.assertEqual(response.status_code, 201)
        created_project = response.json()
        self.assertTrue(created_project["slug"].startswith("alpha-research-"))

        main_document = self.session.query(MainDocument).filter(MainDocument.project_id == created_project["id"]).one()
        sections = (
            self.session.query(MainDocumentSection)
            .filter(MainDocumentSection.main_document_id == main_document.id)
            .order_by(MainDocumentSection.display_order.asc())
            .all()
        )

        self.assertEqual(len(sections), 5)
        self.assertEqual(
            [section.section_id for section in sections],
            [section_id for section_id, _title, _order in PREDEFINED_MAIN_DOCUMENT_SECTIONS],
        )

    def test_listing_projects_only_returns_memberships_for_current_user(self) -> None:
        assert self.client is not None
        assert self.session is not None
        alice_id = "00000000-0000-0000-0000-000000000001"
        bob_id = "00000000-0000-0000-0000-000000000002"
        charlie_id = "00000000-0000-0000-0000-000000000003"
        self._seed_user(user_id=alice_id, email="alice@example.com", display_name="Alice")
        self._seed_user(user_id=bob_id, email="bob@example.com", display_name="Bob")
        self._seed_user(user_id=charlie_id, email="charlie@example.com", display_name="Charlie")

        project_a, _ = create_project_with_main_document(
            self.session,
            project_slug="alpha-research",
            project_name="Alpha Research",
            owner_user_id=alice_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        project_c, _ = create_project_with_main_document(
            self.session,
            project_slug="charlie-research",
            project_name="Charlie Research",
            owner_user_id=charlie_id,
            project_id="10000000-0000-0000-0000-000000000002",
            main_document_id="20000000-0000-0000-0000-000000000002",
        )
        self.session.add(
            ProjectMembership(
                id="11000000-0000-0000-0000-000000000010",
                project_id=project_a.id,
                user_id=bob_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        bob_response = self.client.get(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {make_token(user_id=bob_id, email='bob@example.com')}"},
        )
        self.assertEqual(bob_response.status_code, 200)
        self.assertEqual([item["id"] for item in bob_response.json()], [project_a.id])

        charlie_response = self.client.get(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {make_token(user_id=charlie_id, email='charlie@example.com')}"},
        )
        self.assertEqual(charlie_response.status_code, 200)
        self.assertEqual([item["id"] for item in charlie_response.json()], [project_c.id])

    def test_project_update_and_delete_require_owner_role(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000001"
        member_id = "00000000-0000-0000-0000-000000000002"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_user(user_id=member_id, email="member@example.com", display_name="Member")

        project, _ = create_project_with_main_document(
            self.session,
            project_slug="alpha-research",
            project_name="Alpha Research",
            owner_user_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        self.session.add(
            ProjectMembership(
                id="11000000-0000-0000-0000-000000000020",
                project_id=project.id,
                user_id=member_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        update_response = self.client.patch(
            f"/api/v1/projects/{project.id}",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
            json={"name": "Should Fail"},
        )
        self.assertEqual(update_response.status_code, 403)

        delete_response = self.client.delete(
            f"/api/v1/projects/{project.id}",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
        )
        self.assertEqual(delete_response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
