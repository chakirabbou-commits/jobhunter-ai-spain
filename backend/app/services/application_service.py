"""Service candidatures — aucune capacité d'envoi automatique."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, NotApprovedError
from app.db.models import (
    Application,
    ApplicationEvent,
    ApplicationStatus,
    Document,
    Job,
    JobMatch,
    User,
    utcnow,
)
from app.schemas.api import ApplicationCreate, ApplicationEventCreate

FOLLOW_UP_DELAY_DAYS = 10


def create_application(db: Session, *, user: User, payload: ApplicationCreate) -> Application:
    job = db.get(Job, uuid.UUID(payload.job_id))
    if job is None:
        raise NotFoundError("Offre introuvable.")

    existing = db.scalar(
        select(Application).where(Application.user_id == user.id, Application.job_id == job.id)
    )
    if existing is not None:
        raise ConflictError("Une candidature existe déjà pour cette offre.")

    if payload.match_id:
        match = db.get(JobMatch, uuid.UUID(payload.match_id))
        if match is None or match.profile_id not in _profile_ids(db, user.id):
            raise NotFoundError("Match introuvable pour cet utilisateur.")

    for doc_id in (payload.cv_document_id, payload.letter_document_id):
        if doc_id:
            document = db.get(Document, uuid.UUID(doc_id))
            if document is None or document.user_id != user.id:
                raise NotFoundError("Document introuvable pour cet utilisateur.")

    application = Application(
        user_id=user.id,
        job_id=job.id,
        match_id=uuid.UUID(payload.match_id) if payload.match_id else None,
        cv_document_id=uuid.UUID(payload.cv_document_id) if payload.cv_document_id else None,
        letter_document_id=uuid.UUID(payload.letter_document_id) if payload.letter_document_id else None,
        notes=payload.notes,
        status=ApplicationStatus.DRAFT,
    )
    db.add(application)
    db.flush()
    db.add(
        ApplicationEvent(
            application_id=application.id,
            event_type="created",
            payload={"job_title": job.title, "company": job.company_name_raw},
        )
    )
    db.flush()
    return application


def approve(db: Session, *, user: User, application: Application) -> Application:
    _require_owner(user, application)
    application.approved_by_user = True
    if application.status == ApplicationStatus.DRAFT:
        application.status = ApplicationStatus.READY
    db.add(
        ApplicationEvent(
            application_id=application.id,
            event_type="approved",
            payload={"approved_by": str(user.id)},
        )
    )
    db.flush()
    return application


def mark_sent(db: Session, *, user: User, application: Application) -> Application:
    """Action strictement humaine : enregistre l'envoi, n'envoie rien."""
    _require_owner(user, application)
    if not application.approved_by_user:
        raise NotApprovedError(
            "La candidature doit être approuvée explicitement avant d'être marquée comme envoyée."
        )
    now = utcnow()
    application.status = ApplicationStatus.SENT
    application.applied_at = now
    application.follow_up_at = now + timedelta(days=FOLLOW_UP_DELAY_DAYS)
    db.add(
        ApplicationEvent(
            application_id=application.id,
            event_type="sent",
            payload={"recorded_at": now.isoformat(), "note": "Envoi effectué par l'utilisateur"},
        )
    )
    db.flush()
    return application


def add_event(
    db: Session, *, user: User, application: Application, payload: ApplicationEventCreate
) -> ApplicationEvent:
    _require_owner(user, application)
    now = utcnow()
    event = ApplicationEvent(
        application_id=application.id, event_type=payload.event_type, payload=payload.payload
    )
    db.add(event)

    if payload.event_type in ("response", "acknowledged"):
        application.status = ApplicationStatus.ACKNOWLEDGED
        application.responded_at = application.responded_at or now
    elif payload.event_type == "interview":
        application.status = ApplicationStatus.INTERVIEW
        application.responded_at = application.responded_at or now
    elif payload.event_type == "offer":
        application.status = ApplicationStatus.OFFER
        application.responded_at = application.responded_at or now
    elif payload.event_type == "rejected":
        application.status = ApplicationStatus.REJECTED
        application.responded_at = application.responded_at or now
    db.flush()
    return event


def get_application(db: Session, user_id: uuid.UUID, application_id: uuid.UUID) -> Application:
    application = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user_id)
    )
    if application is None:
        raise NotFoundError("Candidature introuvable.")
    return application


def list_applications(
    db: Session, user_id: uuid.UUID, status: str | None = None
) -> list[Application]:
    stmt = select(Application).where(Application.user_id == user_id)
    if status:
        stmt = stmt.where(Application.status == ApplicationStatus(status))
    return list(db.scalars(stmt.order_by(Application.created_at.desc())))


def _require_owner(user: User, application: Application) -> None:
    if application.user_id != user.id:
        raise NotFoundError("Candidature introuvable.")


def _profile_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    from app.db.models import Profile

    return set(db.scalars(select(Profile.id).where(Profile.user_id == user_id)))
