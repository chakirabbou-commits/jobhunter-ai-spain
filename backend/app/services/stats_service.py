"""Statistiques du tableau de bord."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Application,
    ApplicationStatus,
    Company,
    Document,
    DocumentKind,
    Job,
    JobMatch,
    JobStatus,
    Profile,
)


def dashboard(db: Session, user_id: uuid.UUID) -> dict:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id, Profile.is_active.is_(True)))

    jobs_found = db.scalar(
        select(func.count(Job.id)).where(Job.status != JobStatus.EXPIRED)
    ) or 0

    jobs_compatible = 0
    best_matches = []
    if profile is not None:
        jobs_compatible = db.scalar(
            select(func.count(JobMatch.id)).where(
                JobMatch.profile_id == profile.id, JobMatch.score >= 65
            )
        ) or 0
        best_matches = list(
            db.scalars(
                select(JobMatch)
                .where(JobMatch.profile_id == profile.id)
                .order_by(JobMatch.score.desc())
                .limit(5)
            )
        )

    companies = db.scalar(
        select(func.count(Company.id)).where(Company.french_speaking_flag.is_(True))
    ) or 0
    cv_generated = db.scalar(
        select(func.count(Document.id)).where(
            Document.user_id == user_id,
            Document.kind == DocumentKind.CV,
            Document.is_original.is_(False),
        )
    ) or 0
    letters = db.scalar(
        select(func.count(Document.id)).where(
            Document.user_id == user_id, Document.kind == DocumentKind.COVER_LETTER
        )
    ) or 0
    sent = db.scalar(
        select(func.count(Application.id)).where(
            Application.user_id == user_id,
            Application.status.notin_([ApplicationStatus.DRAFT, ApplicationStatus.READY]),
        )
    ) or 0
    answered = db.scalar(
        select(func.count(Application.id)).where(
            Application.user_id == user_id, Application.responded_at.is_not(None)
        )
    ) or 0

    return {
        "jobs_found": jobs_found,
        "jobs_compatible": jobs_compatible,
        "companies_identified": companies,
        "cv_generated": cv_generated,
        "letters_prepared": letters,
        "applications_sent": sent,
        "applications_answered": answered,
        "response_rate": round(answered / sent, 3) if sent else 0.0,
        "best_matches": best_matches,
    }


def funnel(db: Session, user_id: uuid.UUID) -> dict:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id, Profile.is_active.is_(True)))
    discovered = db.scalar(select(func.count(Job.id))) or 0
    matched = (
        db.scalar(select(func.count(JobMatch.id)).where(JobMatch.profile_id == profile.id)) or 0
        if profile
        else 0
    )
    shortlisted = (
        db.scalar(
            select(func.count(JobMatch.id)).where(
                JobMatch.profile_id == profile.id, JobMatch.score >= 65
            )
        )
        or 0
        if profile
        else 0
    )
    documented = db.scalar(
        select(func.count(Document.id)).where(
            Document.user_id == user_id, Document.kind == DocumentKind.CV, Document.is_original.is_(False)
        )
    ) or 0
    applied = db.scalar(
        select(func.count(Application.id)).where(
            Application.user_id == user_id,
            Application.status.notin_([ApplicationStatus.DRAFT, ApplicationStatus.READY]),
        )
    ) or 0
    answered = db.scalar(
        select(func.count(Application.id)).where(
            Application.user_id == user_id, Application.responded_at.is_not(None)
        )
    ) or 0
    return {
        "discovered": discovered,
        "matched": matched,
        "shortlisted": shortlisted,
        "documented": documented,
        "applied": applied,
        "answered": answered,
    }


def timeseries(db: Session, user_id: uuid.UUID, days: int = 30) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(
        select(func.date(Job.first_seen_at).label("day"), func.count(Job.id))
        .where(Job.first_seen_at >= since)
        .group_by("day")
        .order_by("day")
    ).all()
    return [{"date": str(day), "jobs": count} for day, count in rows]
