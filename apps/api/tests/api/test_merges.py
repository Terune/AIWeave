from __future__ import annotations

import hashlib
import os
import pathlib
import sys
import time
import unittest
import uuid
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
    DraftCitation,
    DraftStatus,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MembershipRole,
    MergeEvent,
    MergeEventCitation,
    ProjectMembership,
    ReviewAction,
    ReviewDecision,
    SourceChunk,
    SourceDocument,
    SourceDocumentVersion,
    SourceKind,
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


class MergesApiTests(unittest.TestCase):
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

    def _seed_project(self, *, owner_id: str, project_id: str, main_document_id: str) -> tuple[str, str, dict[str, MainDocumentSection]]:
        assert self.session is not None
        project, main_document = create_project_with_main_document(
            self.session,
            project_slug=f"project-{project_id[-6:]}",
            project_name=f"Project {project_id[-6:]}",
            owner_user_id=owner_id,
            project_id=project_id,
            main_document_id=main_document_id,
        )
        sections = {
            section.section_id: section
            for section in self.session.scalars(
                select(MainDocumentSection).where(MainDocumentSection.main_document_id == main_document.id)
            ).all()
        }
        self.session.commit()
        return project.id, main_document.id, sections

    def _seed_section_version(
        self,
        *,
        section_db_id: str,
        version_number: int,
        content_markdown: str,
        created_by_user_id: str,
    ) -> MainDocumentSectionVersion:
        assert self.session is not None
        version = MainDocumentSectionVersion(
            id=str(uuid.uuid4()),
            main_document_section_id=section_db_id,
            version_number=version_number,
            version_hash=hashlib.sha256(content_markdown.encode("utf-8")).hexdigest(),
            content_markdown=content_markdown,
            created_by_user_id=created_by_user_id,
        )
        self.session.add(version)
        self.session.commit()
        return version

    def _seed_source_with_chunk(self, *, project_id: str, owner_id: str) -> tuple[SourceDocumentVersion, SourceChunk]:
        assert self.session is not None
        source = SourceDocument(
            id=str(uuid.uuid4()),
            project_id=project_id,
            title="reference.pdf",
            source_kind=SourceKind.pdf,
            created_by_user_id=owner_id,
        )
        source_version = SourceDocumentVersion(
            id=str(uuid.uuid4()),
            source_document_id=source.id,
            version_number=1,
            storage_path="/tmp/reference.pdf",
            file_hash="file-hash",
            file_size_bytes=123,
            mime_type="application/pdf",
            uploader_user_id=owner_id,
        )
        chunk = SourceChunk(
            id=str(uuid.uuid4()),
            source_document_version_id=source_version.id,
            chunk_id="chunk-0001",
            chunk_index=0,
            locator_metadata={"page": 1},
            excerpt="Evidence excerpt",
            content="Evidence full content",
        )
        self.session.add_all([source, source_version, chunk])
        self.session.commit()
        return source_version, chunk

    def _seed_approved_draft(
        self,
        *,
        project_id: str,
        author_user_id: str,
        reviewer_user_id: str,
        target_section_id: str,
        content_markdown: str,
        target_section_version_hash: str,
    ) -> Draft:
        assert self.session is not None
        snapshot_hash = hashlib.sha256(content_markdown.encode("utf-8")).hexdigest()
        draft = Draft(
            id=str(uuid.uuid4()),
            project_id=project_id,
            author_user_id=author_user_id,
            target_section_id=target_section_id,
            status=DraftStatus.approved,
            content_markdown=content_markdown,
            snapshot_hash=snapshot_hash,
            target_section_version_hash=target_section_version_hash,
        )
        self.session.add(draft)
        self.session.flush()

        self.session.add(
            ReviewDecision(
                id=str(uuid.uuid4()),
                draft_id=draft.id,
                reviewer_user_id=reviewer_user_id,
                action=ReviewAction.approve,
                comment="Approved",
                approved_snapshot_hash=snapshot_hash,
                approved_target_section_version_hash=target_section_version_hash,
            )
        )
        self.session.commit()
        return draft

    def test_merge_creates_new_section_version_and_marks_draft_merged(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000001"
        reviewer_id = "00000000-0000-0000-0000-000000000002"
        self._seed_user(user_id=owner_id, email="owner@example.com", display_name="Owner")
        self._seed_user(user_id=reviewer_id, email="reviewer@example.com", display_name="Reviewer")

        project_id, _main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000001",
            main_document_id="20000000-0000-0000-0000-000000000001",
        )
        base_version = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Base overview",
            created_by_user_id=owner_id,
        )
        draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Approved change",
            target_section_version_hash=base_version.version_hash,
        )

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner@example.com')}"},
            json={"merge_mode": "append"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()

        merge_event = self.session.get(MergeEvent, payload["merge_event_id"])
        self.assertIsNotNone(merge_event)
        assert merge_event is not None

        new_version = self.session.get(MainDocumentSectionVersion, payload["new_section_version_id"])
        self.assertIsNotNone(new_version)
        assert new_version is not None
        self.assertEqual(new_version.version_number, 2)
        self.assertEqual(new_version.content_markdown, "Base overview\n\nApproved change")
        self.assertEqual(
            new_version.version_hash,
            hashlib.sha256("Base overview\n\nApproved change".encode("utf-8")).hexdigest(),
        )

        refreshed_draft = self.session.get(Draft, draft.id)
        assert refreshed_draft is not None
        self.assertEqual(refreshed_draft.status, DraftStatus.merged)

    def test_merge_copies_draft_citations_to_merge_event_citations(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000011"
        reviewer_id = "00000000-0000-0000-0000-000000000012"
        self._seed_user(user_id=owner_id, email="owner2@example.com", display_name="Owner2")
        self._seed_user(user_id=reviewer_id, email="reviewer2@example.com", display_name="Reviewer2")

        project_id, _main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000011",
            main_document_id="20000000-0000-0000-0000-000000000011",
        )
        base_version = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Base",
            created_by_user_id=owner_id,
        )
        draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Add citation",
            target_section_version_hash=base_version.version_hash,
        )
        source_version, chunk = self._seed_source_with_chunk(project_id=project_id, owner_id=owner_id)
        self.session.add(
            DraftCitation(
                id=str(uuid.uuid4()),
                draft_id=draft.id,
                source_document_version_id=source_version.id,
                chunk_id=chunk.chunk_id,
                excerpt=chunk.excerpt,
                locator_metadata=chunk.locator_metadata,
            )
        )
        self.session.commit()

        response = self.client.post(
            f"/api/v1/drafts/{draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner2@example.com')}"},
            json={"merge_mode": "replace"},
        )

        self.assertEqual(response.status_code, 200)
        merge_event_id = response.json()["merge_event_id"]
        copied_citations = self.session.scalars(
            select(MergeEventCitation).where(MergeEventCitation.merge_event_id == merge_event_id)
        ).all()
        self.assertEqual(len(copied_citations), 1)
        self.assertEqual(copied_citations[0].source_document_version_id, source_version.id)
        self.assertEqual(copied_citations[0].chunk_id, chunk.chunk_id)
        self.assertEqual(copied_citations[0].excerpt, chunk.excerpt)

    def test_append_and_replace_merge_modes(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000021"
        reviewer_id = "00000000-0000-0000-0000-000000000022"
        self._seed_user(user_id=owner_id, email="owner3@example.com", display_name="Owner3")
        self._seed_user(user_id=reviewer_id, email="reviewer3@example.com", display_name="Reviewer3")

        project_id, _main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000021",
            main_document_id="20000000-0000-0000-0000-000000000021",
        )

        overview_base = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Overview base",
            created_by_user_id=owner_id,
        )
        background_base = self._seed_section_version(
            section_db_id=sections["background"].id,
            version_number=1,
            content_markdown="Background base",
            created_by_user_id=owner_id,
        )

        append_draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Overview draft",
            target_section_version_hash=overview_base.version_hash,
        )
        replace_draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="background",
            content_markdown="Background replacement",
            target_section_version_hash=background_base.version_hash,
        )

        append_response = self.client.post(
            f"/api/v1/drafts/{append_draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner3@example.com')}"},
            json={"merge_mode": "append"},
        )
        replace_response = self.client.post(
            f"/api/v1/drafts/{replace_draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner3@example.com')}"},
            json={"merge_mode": "replace"},
        )

        self.assertEqual(append_response.status_code, 200)
        self.assertEqual(replace_response.status_code, 200)

        append_version = self.session.get(MainDocumentSectionVersion, append_response.json()["new_section_version_id"])
        replace_version = self.session.get(MainDocumentSectionVersion, replace_response.json()["new_section_version_id"])
        assert append_version is not None
        assert replace_version is not None

        self.assertEqual(append_version.content_markdown, "Overview base\n\nOverview draft")
        self.assertEqual(replace_version.content_markdown, "Background replacement")

    def test_revision_history_lists_versions_in_section_and_version_order(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000031"
        reviewer_id = "00000000-0000-0000-0000-000000000032"
        self._seed_user(user_id=owner_id, email="owner4@example.com", display_name="Owner4")
        self._seed_user(user_id=reviewer_id, email="reviewer4@example.com", display_name="Reviewer4")

        project_id, main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000031",
            main_document_id="20000000-0000-0000-0000-000000000031",
        )
        overview_v1 = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Overview v1",
            created_by_user_id=owner_id,
        )
        _background_v1 = self._seed_section_version(
            section_db_id=sections["background"].id,
            version_number=1,
            content_markdown="Background v1",
            created_by_user_id=owner_id,
        )
        draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Overview merged",
            target_section_version_hash=overview_v1.version_hash,
        )

        merge_response = self.client.post(
            f"/api/v1/drafts/{draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner4@example.com')}"},
            json={"merge_mode": "replace"},
        )
        self.assertEqual(merge_response.status_code, 200)

        history_response = self.client.get(
            f"/api/v1/main-documents/{main_document_id}/history",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner4@example.com')}"},
        )
        self.assertEqual(history_response.status_code, 200)
        history = history_response.json()

        overview_items = [item for item in history if item["section_id"] == "overview"]
        self.assertEqual([item["version_number"] for item in overview_items], [2, 1])
        self.assertIsNotNone(overview_items[0]["merge_event_id"])
        self.assertEqual(overview_items[0]["merge_mode"], "replace")
        self.assertFalse(overview_items[0]["is_revert"])

    def test_revert_creates_new_version_with_historical_content(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000041"
        reviewer_id = "00000000-0000-0000-0000-000000000042"
        self._seed_user(user_id=owner_id, email="owner5@example.com", display_name="Owner5")
        self._seed_user(user_id=reviewer_id, email="reviewer5@example.com", display_name="Reviewer5")

        project_id, _main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000041",
            main_document_id="20000000-0000-0000-0000-000000000041",
        )
        version_1 = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Original overview",
            created_by_user_id=owner_id,
        )
        draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Changed overview",
            target_section_version_hash=version_1.version_hash,
        )
        merge_response = self.client.post(
            f"/api/v1/drafts/{draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner5@example.com')}"},
            json={"merge_mode": "replace"},
        )
        self.assertEqual(merge_response.status_code, 200)

        revert_response = self.client.post(
            f"/api/v1/sections/{sections['overview'].id}/revert",
            headers={"Authorization": f"Bearer {make_token(user_id=owner_id, email='owner5@example.com')}"},
            json={"target_version_id": version_1.id},
        )
        self.assertEqual(revert_response.status_code, 200)

        new_version = self.session.get(MainDocumentSectionVersion, revert_response.json()["new_section_version_id"])
        self.assertIsNotNone(new_version)
        assert new_version is not None
        self.assertEqual(new_version.version_number, 3)
        self.assertEqual(new_version.content_markdown, "Original overview")

        versions = self.session.scalars(
            select(MainDocumentSectionVersion)
            .where(MainDocumentSectionVersion.main_document_section_id == sections["overview"].id)
            .order_by(MainDocumentSectionVersion.version_number.asc())
        ).all()
        self.assertEqual([item.version_number for item in versions], [1, 2, 3])

        revert_event = self.session.get(MergeEvent, revert_response.json()["merge_event_id"])
        self.assertIsNotNone(revert_event)
        assert revert_event is not None
        self.assertEqual(revert_event.merge_mode.value, "replace")

        revert_draft = self.session.get(Draft, revert_event.draft_id)
        self.assertIsNotNone(revert_draft)
        assert revert_draft is not None
        self.assertEqual(revert_draft.status, DraftStatus.merged)

    def test_only_owner_can_merge(self) -> None:
        assert self.client is not None
        assert self.session is not None

        owner_id = "00000000-0000-0000-0000-000000000051"
        member_id = "00000000-0000-0000-0000-000000000052"
        reviewer_id = "00000000-0000-0000-0000-000000000053"
        self._seed_user(user_id=owner_id, email="owner6@example.com", display_name="Owner6")
        self._seed_user(user_id=member_id, email="member6@example.com", display_name="Member6")
        self._seed_user(user_id=reviewer_id, email="reviewer6@example.com", display_name="Reviewer6")

        project_id, _main_document_id, sections = self._seed_project(
            owner_id=owner_id,
            project_id="10000000-0000-0000-0000-000000000051",
            main_document_id="20000000-0000-0000-0000-000000000051",
        )
        self.session.add(
            ProjectMembership(
                id="11000000-0000-0000-0000-000000000051",
                project_id=project_id,
                user_id=member_id,
                role=MembershipRole.member,
            )
        )
        self.session.commit()

        base_version = self._seed_section_version(
            section_db_id=sections["overview"].id,
            version_number=1,
            content_markdown="Owner only",
            created_by_user_id=owner_id,
        )
        draft = self._seed_approved_draft(
            project_id=project_id,
            author_user_id=owner_id,
            reviewer_user_id=reviewer_id,
            target_section_id="overview",
            content_markdown="Should fail for member",
            target_section_version_hash=base_version.version_hash,
        )

        member_response = self.client.post(
            f"/api/v1/drafts/{draft.id}/merge",
            headers={"Authorization": f"Bearer {make_token(user_id=member_id, email='member6@example.com')}"},
            json={"merge_mode": "replace"},
        )
        self.assertEqual(member_response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
