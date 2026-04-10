from __future__ import annotations

import pathlib
import sys
import unittest

from sqlalchemy.exc import IntegrityError

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.models.domain import (
    AuthIdentity,
    DocumentAccessRole,
    Draft,
    DraftIntent,
    DraftStatus,
    MainDocument,
    MainDocumentAccessGrant,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MergeEvent,
    MergeMode,
    PREDEFINED_MAIN_DOCUMENT_SECTIONS,
    ProjectMembership,
    ReviewDecision,
    ReviewAction,
    SourceDocumentAccessGrant,
    SourceDocumentVersion,
    StorageRootSetting,
    User,
)
from app.services.domain_bootstrap import (
    DomainInvariantError,
    create_main_document_for_project,
    ensure_user_for_verified_identity,
)
from tests.domain.fixtures import FIXTURE_IDS, create_sqlite_session, seed_domain_fixture


class DomainInvariantTests(unittest.TestCase):
    def setUp(self) -> None:
        self.session = create_sqlite_session()

    def tearDown(self) -> None:
        self.session.close()

    def test_project_bootstrap_creates_one_main_document_with_stable_sections(self) -> None:
        fixture = seed_domain_fixture(self.session)

        main_document_count = (
            self.session.query(MainDocument)
            .filter(MainDocument.project_id == fixture.project_id)
            .count()
        )
        self.assertEqual(main_document_count, 1)

        section_ids = [
            section.section_id
            for section in self.session.query(MainDocumentSection)
            .filter(MainDocumentSection.main_document_id == fixture.main_document_id)
            .order_by(MainDocumentSection.display_order.asc())
            .all()
        ]
        self.assertEqual(
            section_ids,
            [section_id for section_id, _title, _order in PREDEFINED_MAIN_DOCUMENT_SECTIONS],
        )

    def test_second_main_document_for_same_project_fails_at_db_constraint_level(self) -> None:
        fixture = seed_domain_fixture(self.session)

        self.session.add(
            MainDocument(
                id="20000000-0000-0000-0000-000000000002",
                project_id=fixture.project_id,
            )
        )

        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_provider_identities_merge_by_verified_normalized_email(self) -> None:
        user, _google_identity = ensure_user_for_verified_identity(
            self.session,
            provider="google",
            provider_subject="google-alice-test",
            email="Alice@Example.com",
            is_email_verified=True,
            display_name="Alice",
            user_id="00000000-0000-0000-0000-00000000aaaa",
            identity_id="01000000-0000-0000-0000-00000000aaaa",
        )

        same_user, _microsoft_identity = ensure_user_for_verified_identity(
            self.session,
            provider="microsoft",
            provider_subject="ms-alice-test",
            email="alice@example.com",
            is_email_verified=True,
            display_name="Alice M",
            identity_id="01000000-0000-0000-0000-00000000aaab",
        )
        self.session.commit()

        users = self.session.query(User).filter(User.normalized_email == "alice@example.com").all()
        identities = (
            self.session.query(AuthIdentity)
            .filter(AuthIdentity.normalized_email == "alice@example.com")
            .order_by(AuthIdentity.provider.asc())
            .all()
        )

        self.assertEqual(len(users), 1)
        self.assertEqual(user.id, same_user.id)
        self.assertEqual(len(identities), 2)
        self.assertEqual(identities[0].user_id, identities[1].user_id)

    def test_duplicate_merge_for_same_review_decision_is_blocked(self) -> None:
        fixture = seed_domain_fixture(self.session)

        section_version = (
            self.session.query(MainDocumentSectionVersion)
            .filter(MainDocumentSectionVersion.version_hash == "hash-overview-v1")
            .one()
        )
        review_decision = (
            self.session.query(ReviewDecision)
            .filter(ReviewDecision.draft_id == fixture.approved_draft_id)
            .one()
        )

        self.session.add(
            MergeEvent(
                id="70000000-0000-0000-0000-000000000001",
                project_id=fixture.project_id,
                draft_id=fixture.approved_draft_id,
                review_decision_id=review_decision.id,
                resulting_section_version_id=section_version.id,
                merge_mode=MergeMode.append,
                merged_snapshot_hash=review_decision.approved_snapshot_hash,
                target_section_version_hash=review_decision.approved_target_section_version_hash,
                target_section_id="overview",
                draft_author_user_id=FIXTURE_IDS["alice_user"],
                reviewer_user_id=FIXTURE_IDS["bob_user"],
                merged_by_user_id=FIXTURE_IDS["bob_user"],
            )
        )
        self.session.commit()

        self.session.add(
            MergeEvent(
                id="70000000-0000-0000-0000-000000000002",
                project_id=fixture.project_id,
                draft_id=fixture.approved_draft_id,
                review_decision_id=review_decision.id,
                resulting_section_version_id="22000000-0000-0000-0000-000000000099",
                merge_mode=MergeMode.replace,
                merged_snapshot_hash=review_decision.approved_snapshot_hash,
                target_section_version_hash=review_decision.approved_target_section_version_hash,
                target_section_id="overview",
                draft_author_user_id=FIXTURE_IDS["alice_user"],
                reviewer_user_id=FIXTURE_IDS["bob_user"],
                merged_by_user_id=FIXTURE_IDS["alice_user"],
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_review_decision_for_approval_requires_snapshot_and_section_hash(self) -> None:
        fixture = seed_domain_fixture(self.session)

        self.session.add(
            ReviewDecision(
                id="60000000-0000-0000-0000-000000000099",
                draft_id=fixture.pending_draft_id,
                reviewer_user_id=FIXTURE_IDS["bob_user"],
                action=ReviewAction.approve,
                comment="Missing hashes should fail",
                approved_snapshot_hash=None,
                approved_target_section_version_hash=None,
            )
        )

        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_source_document_versions_are_immutable_and_unique_per_version_number(self) -> None:
        seed_domain_fixture(self.session)

        existing_version = (
            self.session.query(SourceDocumentVersion)
            .filter(SourceDocumentVersion.id == "41000000-0000-0000-0000-000000000001")
            .one()
        )

        self.session.add(
            SourceDocumentVersion(
                id="41000000-0000-0000-0000-000000009999",
                source_document_id=existing_version.source_document_id,
                version_number=existing_version.version_number,
                storage_path="/tmp/fixtures/duplicate.pdf",
                file_hash="sha256:dup",
                file_size_bytes=11,
                mime_type="application/pdf",
                uploader_user_id=FIXTURE_IDS["alice_user"],
                is_immutable=True,
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.commit()

        self.session.rollback()
        self.session.add(
            SourceDocumentVersion(
                id="41000000-0000-0000-0000-000000009998",
                source_document_id=existing_version.source_document_id,
                version_number=2,
                storage_path="/tmp/fixtures/not-immutable.pdf",
                file_hash="sha256:not-immutable",
                file_size_bytes=22,
                mime_type="application/pdf",
                uploader_user_id=FIXTURE_IDS["alice_user"],
                is_immutable=False,
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_fixture_contains_expected_memberships_and_draft_snapshots(self) -> None:
        fixture = seed_domain_fixture(self.session)

        membership_roles = {
            membership.user_id: membership.role.value
            for membership in self.session.query(ProjectMembership)
            .filter(ProjectMembership.project_id == fixture.project_id)
            .all()
        }
        self.assertEqual(membership_roles[FIXTURE_IDS["alice_user"]], "owner")
        self.assertEqual(membership_roles[FIXTURE_IDS["bob_user"]], "member")

        approved_review = (
            self.session.query(ReviewDecision)
            .filter(ReviewDecision.draft_id == fixture.approved_draft_id)
            .one()
        )
        self.assertEqual(approved_review.approved_snapshot_hash, "snapshot-approved-v1")
        self.assertEqual(approved_review.approved_target_section_version_hash, "hash-overview-v1")

    def test_domain_helper_prevents_double_main_document_creation_before_commit(self) -> None:
        fixture = seed_domain_fixture(self.session)

        with self.assertRaises(DomainInvariantError):
            create_main_document_for_project(
                self.session,
                project_id=fixture.project_id,
            )

    def test_fixture_contains_document_scoped_access_grants(self) -> None:
        fixture = seed_domain_fixture(self.session)

        main_doc_bob_access = (
            self.session.query(MainDocumentAccessGrant)
            .filter(
                MainDocumentAccessGrant.main_document_id == fixture.main_document_id,
                MainDocumentAccessGrant.user_id == FIXTURE_IDS["bob_user"],
            )
            .one()
        )
        source_doc_bob_access = (
            self.session.query(SourceDocumentAccessGrant)
            .filter(
                SourceDocumentAccessGrant.source_document_id == fixture.source_pdf_id,
                SourceDocumentAccessGrant.user_id == FIXTURE_IDS["bob_user"],
            )
            .one()
        )

        self.assertEqual(main_doc_bob_access.access_role, DocumentAccessRole.viewer)
        self.assertEqual(source_doc_bob_access.access_role, DocumentAccessRole.viewer)

    def test_main_document_access_grant_unique_per_document_user(self) -> None:
        fixture = seed_domain_fixture(self.session)

        self.session.add(
            MainDocumentAccessGrant(
                id="23000000-0000-0000-0000-000000000099",
                main_document_id=fixture.main_document_id,
                user_id=FIXTURE_IDS["bob_user"],
                access_role=DocumentAccessRole.editor,
                granted_by_user_id=FIXTURE_IDS["alice_user"],
            )
        )

        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_source_document_access_grant_unique_per_document_user(self) -> None:
        fixture = seed_domain_fixture(self.session)

        self.session.add(
            SourceDocumentAccessGrant(
                id="43000000-0000-0000-0000-000000000099",
                source_document_id=fixture.source_pdf_id,
                user_id=FIXTURE_IDS["bob_user"],
                access_role=DocumentAccessRole.editor,
                granted_by_user_id=FIXTURE_IDS["alice_user"],
            )
        )

        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_storage_root_setting_is_persisted_and_unique_by_setting_key(self) -> None:
        seed_domain_fixture(self.session)

        persisted_setting = (
            self.session.query(StorageRootSetting)
            .filter(StorageRootSetting.setting_key == "artifact_storage_root")
            .one()
        )
        self.assertEqual(persisted_setting.storage_root_path, "/var/lib/aiweave/artifacts")

        self.session.add(
            StorageRootSetting(
                id="90000000-0000-0000-0000-000000000099",
                setting_key="artifact_storage_root",
                storage_root_path="/srv/override",
                updated_by_user_id=FIXTURE_IDS["alice_user"],
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_fixture_contains_explicit_revert_proposal_with_restore_target(self) -> None:
        fixture = seed_domain_fixture(self.session)

        revert_draft = self.session.query(Draft).filter(Draft.id == fixture.revert_draft_id).one()
        self.assertEqual(revert_draft.draft_intent, DraftIntent.revert_restore)
        self.assertEqual(revert_draft.target_section_version_hash, "hash-overview-v2")
        self.assertIsNotNone(revert_draft.restore_section_version_id)

        restored_version = (
            self.session.query(MainDocumentSectionVersion)
            .filter(MainDocumentSectionVersion.id == revert_draft.restore_section_version_id)
            .one()
        )
        self.assertEqual(restored_version.version_hash, "hash-overview-v1")

    def test_revert_proposal_requires_restore_section_version_reference(self) -> None:
        fixture = seed_domain_fixture(self.session)

        self.session.add(
            Draft(
                id="30000000-0000-0000-0000-000000000099",
                project_id=fixture.project_id,
                author_user_id=FIXTURE_IDS["alice_user"],
                target_section_id="overview",
                draft_intent=DraftIntent.revert_restore,
                status=DraftStatus.pending,
                content_markdown="Revert without target should fail",
                snapshot_hash="snapshot-revert-invalid",
                target_section_version_hash="hash-overview-v2",
                restore_section_version_id=None,
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.commit()

    def test_normal_draft_intent_is_distinct_from_revert(self) -> None:
        fixture = seed_domain_fixture(self.session)

        normal_draft = self.session.query(Draft).filter(Draft.id == fixture.pending_draft_id).one()
        self.assertEqual(normal_draft.draft_intent, DraftIntent.content_change)


if __name__ == "__main__":
    unittest.main()
