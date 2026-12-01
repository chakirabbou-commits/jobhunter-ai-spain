"""Candidatures — suivi humain, aucune capacité d'envoi automatique."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Query, status
from sqlalchemy.orm import Session

from app.agents.application_manager import ApplicationManagerAgent
from app.agents.base import AgentContext
from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.db.models import (
    Application,
    ApplicationEvent,
    ApplicationStatus,
    Job,
    JobMatch,
    utcnow,
)
from app.llm.budget import RunBudget
from app.llm.factory import build_provider
from app.schemas.api import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationEventCreate,
    ApplicationEventOut,
    ApplicationOut,
)
from app.services import application_service, audit

router = APIRouter(prefix="/applications", tags=["applications"])

FOLLOW_UP_DELAY_DAYS = application_service.FOLLOW_UP_DELAY_DAYS


# --------------------------------------------------------------------------- #
# Création / lecture
# --------------------------------------------------------------------------- #
@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate, user: CurrentUser, db: DbSession
) -> ApplicationOut:
    application = application_service.create_application(db, user=user, payload=payload)
    audit.log(
        db,
        user_id=user.id,
        action="application.create",
        entity="application",
        entity_id=application.id,
        payload={"job_id": str(application.job_id)},
    )
    db.commit()
    db.refresh(application)
    return out(ApplicationOut, application)


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    user: CurrentUser,
    db: DbSession,
    application_status: str | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
) -> list[ApplicationOut]:
    try:
        applications = application_service.list_applications(
            db, user.id, status=application_status
        )
    except ValueError as exc:
        raise ValidationError(f"Statut de candidature invalide : {application_status}") from exc
    return out(list[ApplicationOut], applications[:limit])


@router.get("/stats")
async def application_stats(user: CurrentUser, db: DbSession) -> dict:
    """Statistiques calculées par l'agent déterministe (aucun LLM)."""
    applications = application_service.list_applications(db, user.id)
    payload = [_agent_payload(db, application) for application in applications]
    result = await _run_manager(payload)
    return result.get("stats", {})


# --------------------------------------------------------------------------- #
# Détail / actions humaines
# --------------------------------------------------------------------------- #
@router.get("/{application_id}", response_model=ApplicationDetail)
def get_application(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ApplicationDetail:
    application = application_service.get_application(db, user.id, application_id)
    detail = out(ApplicationDetail, application)
    detail.events = out(
        list[ApplicationEventOut],
        sorted(application.events, key=lambda event: event.created_at),
    )
    return detail


@router.post("/{application_id}/approve", response_model=ApplicationOut)
def approve_application(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ApplicationOut:
    application = application_service.get_application(db, user.id, application_id)
    application = application_service.approve(db, user=user, application=application)
    audit.log(
        db,
        user_id=user.id,
        action="application.approve",
        entity="application",
        entity_id=application.id,
    )
    db.commit()
    db.refresh(application)
    return out(ApplicationOut, application)


@router.post("/{application_id}/mark-sent", response_model=ApplicationOut)
def mark_sent(application_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ApplicationOut:
    """Enregistre un envoi effectué par l'humain. Ne transmet rien."""
    application = application_service.get_application(db, user.id, application_id)
    application = application_service.mark_sent(db, user=user, application=application)
    audit.log(
        db,
        user_id=user.id,
        action="application.mark_sent",
        entity="application",
        entity_id=application.id,
        payload={"note": "Envoi déclaré par l'utilisateur"},
    )
    db.commit()
    db.refresh(application)
    return out(ApplicationOut, application)


@router.post("/{application_id}/events", response_model=ApplicationEventOut)
def add_event(
    application_id: uuid.UUID,
    payload: ApplicationEventCreate,
    user: CurrentUser,
    db: DbSession,
) -> ApplicationEventOut:
    application = application_service.get_application(db, user.id, application_id)
    event = application_service.add_event(
        db, user=user, application=application, payload=payload
    )
    audit.log(
        db,
        user_id=user.id,
        action="application.event",
        entity="application",
        entity_id=application.id,
        payload={"event_type": payload.event_type},
    )
    db.commit()
    db.refresh(event)
    return out(ApplicationEventOut, event)


@router.post("/{application_id}/follow-up")
async def draft_follow_up(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> dict:
    """Génère un brouillon de relance. Le message n'est jamais envoyé."""
    application = application_service.get_application(db, user.id, application_id)
    if application.applied_at is None:
        raise ConflictError(
            "La candidature doit d'abord être marquée comme envoyée avant de préparer une relance."
        )
    if application.status in (
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
        ApplicationStatus.OFFER,
    ):
        raise ConflictError("Cette candidature est clôturée : aucune relance n'est proposée.")

    result = await _run_manager([_agent_payload(db, application)], follow_up_days=0)
    follow_ups = result.get("follow_ups_due", [])
    if not follow_ups:
        return {
            "application_id": str(application.id),
            "follow_up_due": False,
            "draft": None,
            "message": "Aucune relance due pour le moment.",
        }

    draft = follow_ups[0]
    now = utcnow()
    application.follow_up_count += 1
    application.follow_up_at = now + timedelta(days=FOLLOW_UP_DELAY_DAYS)
    event = ApplicationEvent(
        application_id=application.id,
        event_type="follow_up_drafted",
        payload={
            "subject": draft.get("draft_subject"),
            "body": draft.get("draft_body"),
            "days_since": draft.get("days_since"),
            "sent": False,
        },
    )
    db.add(event)
    audit.log(
        db,
        user_id=user.id,
        action="application.follow_up_draft",
        entity="application",
        entity_id=application.id,
    )
    db.commit()
    db.refresh(event)
    return {
        "application_id": str(application.id),
        "follow_up_due": True,
        "draft": draft,
        "event_id": str(event.id),
        "sent": False,
    }


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
async def _run_manager(applications: list[dict[str, Any]], follow_up_days: int = 10) -> dict:
    agent = ApplicationManagerAgent()
    ctx = AgentContext(provider=build_provider(force_mock=True), budget=RunBudget())
    return await agent.run(
        {"applications": applications, "follow_up_days": follow_up_days}, ctx
    )


def _agent_payload(db: Session, application: Application) -> dict[str, Any]:
    job = db.get(Job, application.job_id)
    if job is None:
        raise NotFoundError("Offre introuvable pour cette candidature.")
    score = None
    if application.match_id:
        match = db.get(JobMatch, application.match_id)
        if match is not None:
            score = float(match.score)
    return {
        "id": str(application.id),
        "status": application.status.value,
        "applied_at": application.applied_at.isoformat() if application.applied_at else None,
        "responded_at": application.responded_at.isoformat() if application.responded_at else None,
        "company": job.company_name_raw,
        "job_title": job.title,
        "city": job.city,
        "sector": job.sector,
        "score": score,
    }
