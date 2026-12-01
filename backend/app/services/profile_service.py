"""Service profil professionnel."""

from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Document, DocumentFormat, DocumentKind, Profile, User
from app.documents.storage import relative_to_storage
from app.schemas.profile import ProfileUpdate, StructuredProfile
from app.services.serializers import apply_structured, profile_to_schema


def get_active_profile(db: Session, user_id: uuid.UUID) -> Profile | None:
    return db.scalar(
        select(Profile).where(Profile.user_id == user_id, Profile.is_active.is_(True))
    )


def require_active_profile(db: Session, user_id: uuid.UUID) -> Profile:
    profile = get_active_profile(db, user_id)
    if profile is None:
        raise NotFoundError("Aucun profil actif. Importez d'abord un CV.")
    return profile


def get_schema(db: Session, user_id: uuid.UUID) -> StructuredProfile:
    return profile_to_schema(require_active_profile(db, user_id))


def record_original_document(
    db: Session,
    *,
    user: User,
    path: Path,
    filename: str,
    sha256: str,
    fmt: str,
) -> Document:
    document = Document(
        user_id=user.id,
        kind=DocumentKind.CV,
        language="fr",
        version=1,
        is_original=True,
        format=DocumentFormat.DOCX if fmt == "docx" else DocumentFormat.PDF,
        file_path=relative_to_storage(path),
        file_sha256=sha256,
        content={"filename": filename},
    )
    db.add(document)
    db.flush()
    return document


def upsert_from_structured(
    db: Session,
    *,
    user: User,
    structured: StructuredProfile,
    cv_path: Path | None = None,
    filename: str | None = None,
    sha256: str | None = None,
    original_document_id: uuid.UUID | None = None,
) -> Profile:
    profile = get_active_profile(db, user.id)
    if profile is None:
        profile = Profile(user_id=user.id, version=1, is_active=True)
        db.add(profile)
    else:
        profile.version += 1

    apply_structured(profile, structured)
    if cv_path is not None:
        profile.original_cv_path = relative_to_storage(cv_path)
    if filename:
        profile.original_cv_filename = filename
    if sha256:
        profile.original_cv_sha256 = sha256
    profile.validated_by_user = False
    db.flush()

    if original_document_id is not None:
        original = db.get(Document, original_document_id)
        if original is not None:
            original.content = {**(original.content or {}), "profile_id": str(profile.id)}
    return profile


def update_manual(db: Session, profile: Profile, update: ProfileUpdate) -> Profile:
    profile.version += 1
    if update.headline is not None:
        profile.headline = update.headline
    if update.summary is not None:
        profile.summary = update.summary
    if update.years_experience is not None:
        from decimal import Decimal

        profile.years_experience = Decimal(str(update.years_experience))
    if update.strengths is not None:
        profile.strengths = list(update.strengths)
    if update.gaps is not None:
        profile.gaps = list(update.gaps)
    if update.suggested_titles is not None:
        profile.suggested_titles = list(update.suggested_titles)
    if update.contact is not None:
        contact = dict(profile.contact or {})
        contact.update({k: v for k, v in update.contact.model_dump().items() if v is not None})
        profile.contact = contact
    profile.validated_by_user = False
    db.flush()
    return profile


def validate(db: Session, profile: Profile) -> Profile:
    profile.validated_by_user = True
    db.flush()
    return profile
