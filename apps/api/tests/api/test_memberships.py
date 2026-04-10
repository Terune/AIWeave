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
from app.models.domain import MembershipRole, ProjectMembership, User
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


class MembershipsApiTests(unittest.TestCase):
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

    def test_list_members_returns_project_members_for_member(self) -> None:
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
                id="11000000-0000-0000-0000-000000000002",
                project_id=project.id,
                user_id=member_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        response = self.client.get(
            f"/api/v1/projects/{project.id}/members",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
        )
        self.assertEqual(response.status_code, 200)

        memberships = response.json()
        self.assertEqual({item["user_id"] for item in memberships}, {owner_id, member_id})

    def test_add_member_requires_owner_role(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000001"
        member_id = "00000000-0000-0000-0000-000000000002"
        target_id = "00000000-0000-0000-0000-000000000003"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_user(user_id=member_id, email="member@example.com", display_name="Member")
        self._seed_user(user_id=target_id, email="target@example.com", display_name="Target")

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
                id="11000000-0000-0000-0000-000000000003",
                project_id=project.id,
                user_id=member_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        forbidden = self.client.post(
            f"/api/v1/projects/{project.id}/members",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
            json={"user_id": target_id, "role": "member"},
        )
        self.assertEqual(forbidden.status_code, 403)

        with mock.patch(
            "app.api.v1.memberships.uuid.uuid4",
            side_effect=[uuid.UUID("11000000-0000-0000-0000-000000000099")],
        ):
            created = self.client.post(
                f"/api/v1/projects/{project.id}/members",
                headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
                json={"user_id": target_id, "role": "member"},
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["id"], "11000000-0000-0000-0000-000000000099")

    def test_update_and_remove_member_require_owner_role(self) -> None:
        assert self.client is not None
        assert self.session is not None
        owner_id = "00000000-0000-0000-0000-000000000001"
        member_id = "00000000-0000-0000-0000-000000000002"
        target_id = "00000000-0000-0000-0000-000000000003"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_user(user_id=member_id, email="member@example.com", display_name="Member")
        self._seed_user(user_id=target_id, email="target@example.com", display_name="Target")

        project, _ = create_project_with_main_document(
            self.session,
            project_slug="alpha-research",
            project_name="Alpha Research",
            owner_user_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        self.session.add_all(
            [
                ProjectMembership(
                    id="11000000-0000-0000-0000-000000000010",
                    project_id=project.id,
                    user_id=member_id,
                    role=MembershipRole.member,
                ),
                ProjectMembership(
                    id="11000000-0000-0000-0000-000000000011",
                    project_id=project.id,
                    user_id=target_id,
                    role=MembershipRole.member,
                ),
            ]
        )
        self.session.commit()

        forbidden_update = self.client.patch(
            f"/api/v1/projects/{project.id}/members/{target_id}",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
            json={"role": "member"},
        )
        self.assertEqual(forbidden_update.status_code, 403)

        owner_update = self.client.patch(
            f"/api/v1/projects/{project.id}/members/{target_id}",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
            json={"role": "member"},
        )
        self.assertEqual(owner_update.status_code, 200)

        forbidden_delete = self.client.delete(
            f"/api/v1/projects/{project.id}/members/{target_id}",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member@example.com')}"},
        )
        self.assertEqual(forbidden_delete.status_code, 403)

        owner_delete = self.client.delete(
            f"/api/v1/projects/{project.id}/members/{target_id}",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
        )
        self.assertEqual(owner_delete.status_code, 204)


if __name__ == "__main__":
    unittest.main()
