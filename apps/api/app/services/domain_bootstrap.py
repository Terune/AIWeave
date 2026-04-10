"""Domain-oriented helpers used by deterministic fixtures and tests."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.domain import (
    AuthIdentity,
    MainDocument,
    MainDocumentSection,
    MembershipRole,
    PREDEFINED_MAIN_DOCUMENT_SECTIONS,
    Project,
    ProjectMembership,
    User,
)


class DomainInvariantError(ValueError):
    """Raised when domain-level invariant checks fail before commit."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def ensure_user_for_verified_identity(
    session: Session,
    *,
    provider: str,
    provider_subject: str,
    email: str,
    is_email_verified: bool,
    display_name: str,
    avatar_url: str | None = None,
    user_id: str | None = None,
    identity_id: str | None = None,
) -> tuple[User, AuthIdentity]:
    normalized_email = normalize_email(email)

    existing_identity = session.scalar(
        select(AuthIdentity).where(
            AuthIdentity.provider == provider,
            AuthIdentity.provider_subject == provider_subject,
        )
    )
    if existing_identity is not None:
        user = session.get(User, existing_identity.user_id)
        if user is None:
            raise DomainInvariantError("Auth identity points to missing user")
        return user, existing_identity

    user: User | None = None
    if is_email_verified:
        user = session.scalar(select(User).where(User.normalized_email == normalized_email))

    if user is None:
        user = User(
            id=user_id or str(uuid.uuid4()),
            normalized_email=normalized_email,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        session.add(user)
        session.flush()

    identity = AuthIdentity(
        id=identity_id or str(uuid.uuid4()),
        user_id=user.id,
        provider=provider,
        provider_subject=provider_subject,
        provider_email=email,
        normalized_email=normalized_email,
        is_email_verified=is_email_verified,
    )
    session.add(identity)
    session.flush()
    return user, identity


def create_project_with_main_document(
    session: Session,
    *,
    project_slug: str,
    project_name: str,
    owner_user_id: str,
    project_id: str | None = None,
    main_document_id: str | None = None,
) -> tuple[Project, MainDocument]:
    project = Project(
        id=project_id or str(uuid.uuid4()),
        slug=project_slug,
        name=project_name,
        created_by_user_id=owner_user_id,
    )
    session.add(project)
    session.flush()

    membership = ProjectMembership(
        id=str(uuid.uuid4()),
        project_id=project.id,
        user_id=owner_user_id,
        role=MembershipRole.owner,
    )
    session.add(membership)

    main_document = create_main_document_for_project(
        session,
        project_id=project.id,
        main_document_id=main_document_id,
    )
    return project, main_document


def create_main_document_for_project(
    session: Session,
    *,
    project_id: str,
    main_document_id: str | None = None,
) -> MainDocument:

    existing_main_document = session.scalar(select(MainDocument).where(MainDocument.project_id == project_id))
    if existing_main_document is not None:
        raise DomainInvariantError("A project can only have one main document")

    main_document = MainDocument(
        id=main_document_id or str(uuid.uuid4()),
        project_id=project_id,
    )
    session.add(main_document)
    session.flush()

    for section_id, title, display_order in PREDEFINED_MAIN_DOCUMENT_SECTIONS:
        session.add(
            MainDocumentSection(
                id=str(uuid.uuid4()),
                main_document_id=main_document.id,
                section_id=section_id,
                title=title,
                display_order=display_order,
            )
        )

    session.flush()
    return main_document
