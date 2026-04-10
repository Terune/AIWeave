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
from app.models.domain import (
    Draft,
    DraftStatus,
    MainDocument,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MembershipRole,
    ProjectMembership,
    ReviewAction,
    ReviewDecision,
    User,
)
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


class ReviewsApiTests(unittest.TestCase):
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

    def _seed_project_with_section_version(
        self,
        *,
        owner_id: str,
        project_id: str,
        main_document_id: str,
        section_hash: str,
    ) -> tuple[str, str]:
        assert self.session is not None
        project, main_document = create_project_with_main_document(
            self.session,
            project_slug=f"project-{project_id[-6:]}",
            project_name=f"Project {project_id[-6:]}",
            owner_user_id=owner_id,
            project_id=project_id,
            main_document_id=main_document_id,
        )
        target_section = self.session.scalar(
            select(MainDocumentSection).where(
                MainDocumentSection.main_document_id == main_document.id,
                MainDocumentSection.section_id == "overview",
            )
        )
        assert target_section is not None

        self.session.add(
            MainDocumentSectionVersion(
                id="30000000-0000-0000-0000-000000000001",
                main_document_section_id=target_section.id,
                version_number=1,
                version_hash=section_hash,
                content_markdown="Baseline",
                created_by_user_id=owner_id,
            )
        )
        self.session.commit()
        return project.id, target_section.section_id

    def _seed_draft(
        self,
        *,
        draft_id: str,
        project_id: str,
        author_user_id: str,
        target_section_id: str,
        snapshot_hash: str,
        target_section_version_hash: str | None,
        status: DraftStatus = DraftStatus.pending,
    ) -> Draft:
        assert self.session is not None
        draft = Draft(
            id=draft_id,
            project_id=project_id,
            author_user_id=author_user_id,
            target_section_id=target_section_id,
            status=status,
            content_markdown="Edited content",
            snapshot_hash=snapshot_hash,
            target_section_version_hash=target_section_version_hash,
        )
        self.session.add(draft)
        self.session.commit()
        return draft

    def test_approve_and_reject_create_review_decisions_and_update_status(self) -> None:
        assert self.client is not None
        assert self.session is not None

        author_id = "00000000-0000-0000-0000-000000000001"
        reviewer_id = "00000000-0000-0000-0000-000000000002"
        self._seed_user(user_id=author_id, email="author@example.com", display_name="Author")
        self._seed_user(user_id=reviewer_id, email="reviewer@example.com", display_name="Reviewer")

        project_id, target_section_id = self._seed_project_with_section_version(
            owner_id=author_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
            section_hash="section-hash-v1",
        )
        self.session.add(
            ProjectMembership(
                id="11000000-0000-0000-0000-000000000010",
                project_id=project_id,
                user_id=reviewer_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        approved_draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000001",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v1",
            target_section_version_hash="section-hash-v1",
        )

        approve_response = self.client.post(
            f"/api/v1/drafts/{approved_draft.id}/review",
            headers={"Authorization": f"Bearer {make_token(user_id=reviewer_id, email='reviewer@example.com')}"},
            json={"action": "approve", "comment": "Looks good"},
        )
        self.assertEqual(approve_response.status_code, 200)
        approve_payload = approve_response.json()
        self.assertIn("review_decision_id", approve_payload)

        approve_decision = self.session.get(ReviewDecision, approve_payload["review_decision_id"])
        assert approve_decision is not None
        self.assertEqual(approve_decision.action, ReviewAction.approve)
        self.assertEqual(approve_decision.approved_snapshot_hash, "snapshot-v1")
        self.assertEqual(approve_decision.approved_target_section_version_hash, "section-hash-v1")

        refreshed_approved_draft = self.session.get(Draft, approved_draft.id)
        assert refreshed_approved_draft is not None
        self.assertEqual(refreshed_approved_draft.status, DraftStatus.approved)

        rejected_draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000002",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v2",
            target_section_version_hash="section-hash-v1",
        )

        reject_response = self.client.post(
            f"/api/v1/drafts/{rejected_draft.id}/review",
            headers={"Authorization": f"Bearer {make_token(user_id=reviewer_id, email='reviewer@example.com')}"},
            json={"action": "reject", "comment": "Needs revision"},
        )
        self.assertEqual(reject_response.status_code, 200)
        reject_payload = reject_response.json()

        reject_decision = self.session.get(ReviewDecision, reject_payload["review_decision_id"])
        assert reject_decision is not None
        self.assertEqual(reject_decision.action, ReviewAction.reject)
        self.assertIsNone(reject_decision.approved_snapshot_hash)
        self.assertIsNone(reject_decision.approved_target_section_version_hash)

        refreshed_rejected_draft = self.session.get(Draft, rejected_draft.id)
        assert refreshed_rejected_draft is not None
        self.assertEqual(refreshed_rejected_draft.status, DraftStatus.rejected)

        list_response = self.client.get(
            f"/api/v1/drafts/{approved_draft.id}/reviews",
            headers={"Authorization": f"Bearer {make_token(user_id=author_id, email='author@example.com')}"},
        )
        self.assertEqual(list_response.status_code, 200)
        listed = list_response.json()["reviews"]
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["reviewer"]["user_id"], reviewer_id)
        self.assertEqual(listed[0]["reviewer"]["display_name"], "Reviewer")
        self.assertEqual(listed[0]["action"], "approve")

    def test_author_cannot_review_own_draft(self) -> None:
        assert self.client is not None

        author_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=author_id, email="author@example.com", display_name="Author")
        project_id, target_section_id = self._seed_project_with_section_version(
            owner_id=author_id,
            project_id="10000000-0000-0000-0000-000000000002",
            main_document_id="20000000-0000-0000-0000-000000000002",
            section_hash="section-hash-v1",
        )
        draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000010",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v1",
            target_section_version_hash="section-hash-v1",
        )

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/review",
            headers={"Authorization": f"Bearer {make_token(user_id=author_id, email='author@example.com')}"},
            json={"action": "approve"},
        )
        self.assertEqual(response.status_code, 403)

    def test_cannot_approve_when_draft_hash_mismatched(self) -> None:
        assert self.client is not None
        assert self.session is not None

        author_id = "00000000-0000-0000-0000-000000000001"
        reviewer_id = "00000000-0000-0000-0000-000000000002"
        self._seed_user(user_id=author_id, email="author@example.com", display_name="Author")
        self._seed_user(user_id=reviewer_id, email="reviewer@example.com", display_name="Reviewer")
        project_id, target_section_id = self._seed_project_with_section_version(
            owner_id=author_id,
            project_id="10000000-0000-0000-0000-000000000003",
            main_document_id="20000000-0000-0000-0000-000000000003",
            section_hash="section-hash-v1",
        )
        self.session.add(
            ProjectMembership(
                id="11000000-0000-0000-0000-000000000030",
                project_id=project_id,
                user_id=reviewer_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000030",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v1",
            target_section_version_hash="section-hash-v1",
        )

        target_section = self.session.scalar(
            select(MainDocumentSection)
            .join(MainDocument, MainDocument.id == MainDocumentSection.main_document_id)
            .where(
                MainDocument.project_id == project_id,
                MainDocumentSection.section_id == target_section_id,
            )
        )
        assert target_section is not None
        self.session.add(
            MainDocumentSectionVersion(
                id="30000000-0000-0000-0000-000000000031",
                main_document_section_id=target_section.id,
                version_number=2,
                version_hash="section-hash-v2",
                content_markdown="Updated",
                created_by_user_id=author_id,
            )
        )
        self.session.commit()

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/review",
            headers={"Authorization": f"Bearer {make_token(user_id=reviewer_id, email='reviewer@example.com')}"},
            json={"action": "approve"},
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("hashes", response.json()["detail"])
        refreshed_draft = self.session.get(Draft, draft.id)
        assert refreshed_draft is not None
        self.assertEqual(refreshed_draft.status, DraftStatus.stale)

    def test_non_member_cannot_review(self) -> None:
        assert self.client is not None

        author_id = "00000000-0000-0000-0000-000000000001"
        outsider_id = "00000000-0000-0000-0000-000000000004"
        self._seed_user(user_id=author_id, email="author@example.com", display_name="Author")
        self._seed_user(user_id=outsider_id, email="outsider@example.com", display_name="Outsider")

        project_id, target_section_id = self._seed_project_with_section_version(
            owner_id=author_id,
            project_id="10000000-0000-0000-0000-000000000004",
            main_document_id="20000000-0000-0000-0000-000000000004",
            section_hash="section-hash-v1",
        )
        draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000040",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v1",
            target_section_version_hash="section-hash-v1",
        )

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/review",
            headers={"Authorization": f"Bearer {make_token(user_id=outsider_id, email='outsider@example.com')}"},
            json={"action": "reject", "comment": "No access"},
        )

        self.assertEqual(response.status_code, 403)

    def test_request_review_resets_rejected_draft_to_pending_for_author(self) -> None:
        assert self.client is not None
        assert self.session is not None

        author_id = "00000000-0000-0000-0000-000000000001"
        self._seed_user(user_id=author_id, email="author@example.com", display_name="Author")

        project_id, target_section_id = self._seed_project_with_section_version(
            owner_id=author_id,
            project_id="10000000-0000-0000-0000-000000000005",
            main_document_id="20000000-0000-0000-0000-000000000005",
            section_hash="section-hash-v1",
        )
        draft = self._seed_draft(
            draft_id="50000000-0000-0000-0000-000000000050",
            project_id=project_id,
            author_user_id=author_id,
            target_section_id=target_section_id,
            snapshot_hash="snapshot-v1",
            target_section_version_hash="section-hash-v1",
            status=DraftStatus.rejected,
        )

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/request-review",
            headers={"Authorization": f"Bearer {make_token(user_id=author_id, email='author@example.com')}"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "pending")

        refreshed_draft = self.session.get(Draft, draft.id)
        assert refreshed_draft is not None
        self.assertEqual(refreshed_draft.status, DraftStatus.pending)


if __name__ == "__main__":
    unittest.main()
