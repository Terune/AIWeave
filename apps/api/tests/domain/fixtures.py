from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.domain import (
    DocumentAccessRole,
    Draft,
    DraftCitation,
    DraftIntent,
    DraftRationaleNote,
    DraftStatus,
    MainDocumentAccessGrant,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MembershipRole,
    ProjectMembership,
    ReviewAction,
    ReviewDecision,
    SourceChunk,
    SourceDocument,
    SourceDocumentAccessGrant,
    SourceDocumentVersion,
    SourceKind,
    StorageRootSetting,
)
from app.services.domain_bootstrap import create_project_with_main_document, ensure_user_for_verified_identity


FIXTURE_IDS = {
    "alice_user": "00000000-0000-0000-0000-000000000001",
    "bob_user": "00000000-0000-0000-0000-000000000002",
    "project": "10000000-0000-0000-0000-000000000001",
    "main_document": "20000000-0000-0000-0000-000000000001",
    "pending_draft": "30000000-0000-0000-0000-000000000001",
    "approved_draft": "30000000-0000-0000-0000-000000000002",
    "revert_draft": "30000000-0000-0000-0000-000000000003",
    "source_pdf": "40000000-0000-0000-0000-000000000001",
}


@dataclass(frozen=True)
class DomainFixtureBundle:
    alice_user_id: str
    bob_user_id: str
    project_id: str
    main_document_id: str
    pending_draft_id: str
    approved_draft_id: str
    revert_draft_id: str
    source_pdf_id: str


def create_sqlite_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return factory()


def seed_domain_fixture(session: Session) -> DomainFixtureBundle:
    alice_user, _alice_google = ensure_user_for_verified_identity(
        session,
        provider="google",
        provider_subject="google-alice-subject",
        email="alice@example.com",
        is_email_verified=True,
        display_name="Alice",
        user_id=FIXTURE_IDS["alice_user"],
        identity_id="01000000-0000-0000-0000-000000000001",
    )

    bob_user, _bob_microsoft = ensure_user_for_verified_identity(
        session,
        provider="microsoft",
        provider_subject="microsoft-bob-subject",
        email="bob@example.com",
        is_email_verified=True,
        display_name="Bob",
        user_id=FIXTURE_IDS["bob_user"],
        identity_id="01000000-0000-0000-0000-000000000002",
    )

    project, main_document = create_project_with_main_document(
        session,
        project_slug="alpha-research",
        project_name="Alpha Research",
        owner_user_id=alice_user.id,
        project_id=FIXTURE_IDS["project"],
        main_document_id=FIXTURE_IDS["main_document"],
    )

    session.add(
        ProjectMembership(
            id="11000000-0000-0000-0000-000000000002",
            project_id=project.id,
            user_id=bob_user.id,
            role=MembershipRole.member,
        )
    )

    sections = {
        section.section_id: section
        for section in session.query(MainDocumentSection)
        .filter(MainDocumentSection.main_document_id == main_document.id)
        .all()
    }

    section_version = MainDocumentSectionVersion(
        id="22000000-0000-0000-0000-000000000001",
        main_document_section_id=sections["overview"].id,
        version_number=1,
        version_hash="hash-overview-v1",
        content_markdown="Initial overview",
        created_by_user_id=alice_user.id,
    )
    section_version_v2 = MainDocumentSectionVersion(
        id="22000000-0000-0000-0000-000000000002",
        main_document_section_id=sections["overview"].id,
        version_number=2,
        version_hash="hash-overview-v2",
        content_markdown="Updated overview",
        created_by_user_id=bob_user.id,
    )
    session.add_all([section_version, section_version_v2])

    source_pdf = SourceDocument(
        id=FIXTURE_IDS["source_pdf"],
        project_id=project.id,
        title="sample-paper",
        source_kind=SourceKind.pdf,
        created_by_user_id=alice_user.id,
    )
    source_md = SourceDocument(
        id="40000000-0000-0000-0000-000000000002",
        project_id=project.id,
        title="notes",
        source_kind=SourceKind.md,
        created_by_user_id=alice_user.id,
    )
    source_txt = SourceDocument(
        id="40000000-0000-0000-0000-000000000003",
        project_id=project.id,
        title="raw-transcript",
        source_kind=SourceKind.txt,
        created_by_user_id=alice_user.id,
    )
    session.add_all([source_pdf, source_md, source_txt])

    source_versions = [
        SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000001",
            source_document_id=source_pdf.id,
            version_number=1,
            storage_path="/tmp/fixtures/sample-paper-v1.pdf",
            file_hash="sha256:paper-v1",
            file_size_bytes=12345,
            mime_type="application/pdf",
            uploader_user_id=alice_user.id,
        ),
        SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000002",
            source_document_id=source_md.id,
            version_number=1,
            storage_path="/tmp/fixtures/notes-v1.md",
            file_hash="sha256:notes-v1",
            file_size_bytes=456,
            mime_type="text/markdown",
            uploader_user_id=alice_user.id,
        ),
        SourceDocumentVersion(
            id="41000000-0000-0000-0000-000000000003",
            source_document_id=source_txt.id,
            version_number=1,
            storage_path="/tmp/fixtures/raw-transcript-v1.txt",
            file_hash="sha256:transcript-v1",
            file_size_bytes=789,
            mime_type="text/plain",
            uploader_user_id=alice_user.id,
        ),
    ]
    session.add_all(source_versions)

    session.add_all(
        [
            MainDocumentAccessGrant(
                id="23000000-0000-0000-0000-000000000001",
                main_document_id=main_document.id,
                user_id=alice_user.id,
                access_role=DocumentAccessRole.editor,
                granted_by_user_id=alice_user.id,
            ),
            MainDocumentAccessGrant(
                id="23000000-0000-0000-0000-000000000002",
                main_document_id=main_document.id,
                user_id=bob_user.id,
                access_role=DocumentAccessRole.viewer,
                granted_by_user_id=alice_user.id,
            ),
            SourceDocumentAccessGrant(
                id="43000000-0000-0000-0000-000000000001",
                source_document_id=source_pdf.id,
                user_id=alice_user.id,
                access_role=DocumentAccessRole.editor,
                granted_by_user_id=alice_user.id,
            ),
            SourceDocumentAccessGrant(
                id="43000000-0000-0000-0000-000000000002",
                source_document_id=source_pdf.id,
                user_id=bob_user.id,
                access_role=DocumentAccessRole.viewer,
                granted_by_user_id=alice_user.id,
            ),
        ]
    )

    session.add(
        StorageRootSetting(
            id="90000000-0000-0000-0000-000000000001",
            setting_key="artifact_storage_root",
            storage_root_path="/var/lib/aiweave/artifacts",
            description="Persisted root for generated artifacts and derived materials.",
            updated_by_user_id=alice_user.id,
        )
    )

    session.add(
        SourceChunk(
            id="42000000-0000-0000-0000-000000000001",
            source_document_version_id=source_versions[0].id,
            chunk_id="chunk-0001",
            chunk_index=0,
            locator_metadata={"page": 1},
            excerpt="Deterministic fixture excerpt",
            content="Deterministic fixture full content",
        )
    )

    pending_draft = Draft(
        id=FIXTURE_IDS["pending_draft"],
        project_id=project.id,
        author_user_id=alice_user.id,
        target_section_id="overview",
        status=DraftStatus.pending,
        content_markdown="Pending draft content",
        snapshot_hash="snapshot-pending-v1",
        target_section_version_hash="hash-overview-v1",
    )
    approved_draft = Draft(
        id=FIXTURE_IDS["approved_draft"],
        project_id=project.id,
        author_user_id=alice_user.id,
        target_section_id="overview",
        draft_intent=DraftIntent.content_change,
        status=DraftStatus.approved,
        content_markdown="Approved draft content",
        snapshot_hash="snapshot-approved-v1",
        target_section_version_hash="hash-overview-v1",
    )
    revert_draft = Draft(
        id=FIXTURE_IDS["revert_draft"],
        project_id=project.id,
        author_user_id=bob_user.id,
        target_section_id="overview",
        draft_intent=DraftIntent.revert_restore,
        status=DraftStatus.pending,
        content_markdown="Restore overview to historical version.",
        snapshot_hash="snapshot-revert-v1",
        target_section_version_hash="hash-overview-v2",
        restore_section_version_id=section_version.id,
    )
    session.add_all([pending_draft, approved_draft, revert_draft])

    session.add(
        DraftRationaleNote(
            id="50000000-0000-0000-0000-000000000001",
            draft_id=approved_draft.id,
            note_markdown="Private thread rationale summary.",
        )
    )

    session.add(
        DraftCitation(
            id="51000000-0000-0000-0000-000000000001",
            draft_id=approved_draft.id,
            source_document_version_id=source_versions[0].id,
            chunk_id="chunk-0001",
            excerpt="Deterministic fixture excerpt",
            locator_metadata={"page": 1},
        )
    )

    session.add(
        ReviewDecision(
            id="60000000-0000-0000-0000-000000000001",
            draft_id=approved_draft.id,
            reviewer_user_id=bob_user.id,
            action=ReviewAction.approve,
            comment="Looks good",
            approved_snapshot_hash=approved_draft.snapshot_hash,
            approved_target_section_version_hash=approved_draft.target_section_version_hash,
        )
    )

    session.commit()

    return DomainFixtureBundle(
        alice_user_id=alice_user.id,
        bob_user_id=bob_user.id,
        project_id=project.id,
        main_document_id=main_document.id,
        pending_draft_id=pending_draft.id,
        approved_draft_id=approved_draft.id,
        revert_draft_id=revert_draft.id,
        source_pdf_id=source_pdf.id,
    )
