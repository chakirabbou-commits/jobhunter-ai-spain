"""Offres d'emploi, compatibilité et import assisté."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import NotFoundError, ValidationError
from app.db.models import Job, JobMatch, JobStatus, Profile
from app.matching import taxonomy
from app.schemas.api import (
    JobDetail,
    JobImportRequest,
    JobOut,
    MatchOut,
    MatchWithJob,
)
from app.services import criteria_service, document_service, job_service
from app.services.profile_service import get_active_profile

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _resolve_perimeter(
    db: DbSession,
    user: CurrentUser,
    *,
    config_id: uuid.UUID | None,
    countries: str | None,
    cities: str | None,
    city: str | None,
    french_only: bool,
) -> tuple[list[str], list[str], bool, bool]:
    """Retourne (pays cibles, normes de villes, toutes les villes, français requis)."""
    target_countries = [item.upper() for item in _csv(countries)]
    target_cities = _csv(cities)
    if city:
        target_cities = [city]
    required_french = french_only

    if config_id is not None:
        config = criteria_service.get_config(db, user.id, config_id)
        criteria = criteria_service.get_current_criteria(db, config)
        if not target_countries:
            target_countries = [item.upper() for item in criteria.countries]
        if not target_cities:
            target_cities = list(criteria.cities)
        required_french = required_french or criteria.french_requirement == "required"

    target_city_norms = [
        taxonomy.normalize_text(item) for item in target_cities if item and item != "*"
    ]
    if any(item == "*" for item in target_cities):
        target_city_norms = []
    return target_countries, target_city_norms, not target_city_norms, required_french


def _job_in_perimeter(
    job: Job,
    *,
    target_countries: list[str],
    target_city_norms: list[str],
    include_remote: bool,
    required_french: bool,
) -> bool:
    city_norm = taxonomy.normalize_text(job.city or "")
    remote_value = (
        job.remote_type.value if hasattr(job.remote_type, "value") else str(job.remote_type or "")
    ).lower()
    is_remote = remote_value == "remote" or "remote" in city_norm or "anywhere" in city_norm
    if target_countries and job.country.upper() not in target_countries and not is_remote:
        return False
    if target_city_norms:
        if not (is_remote and include_remote) and not any(
            target in city_norm for target in target_city_norms
        ):
            return False
    if required_french and not (job.french_required or job.french_desired):
        return False
    return True


@router.get("", response_model=list[JobOut])
def list_jobs(
    user: CurrentUser,
    db: DbSession,
    city: str | None = None,
    cities: str | None = None,
    countries: str | None = None,
    config_id: uuid.UUID | None = None,
    source: str | None = None,
    job_status: str | None = Query(None, alias="status"),
    french_only: bool = False,
    include_remote: bool = True,
    q: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[JobOut]:
    stmt = select(Job)
    if source:
        stmt = stmt.where(Job.source == source)
    if job_status:
        try:
            stmt = stmt.where(Job.status == JobStatus(job_status))
        except ValueError as exc:
            raise ValidationError(f"Statut d'offre invalide : {job_status}") from exc
    if q:
        stmt = stmt.where(Job.title.ilike(f"%{q}%"))
    stmt = stmt.order_by(Job.first_seen_at.desc()).limit(1000)
    jobs = list(db.scalars(stmt))

    target_countries, target_city_norms, _, required_french = _resolve_perimeter(
        db,
        user,
        config_id=config_id,
        countries=countries,
        cities=cities,
        city=city,
        french_only=french_only,
    )

    filtered = [
        job
        for job in jobs
        if _job_in_perimeter(
            job,
            target_countries=target_countries,
            target_city_norms=target_city_norms,
            include_remote=include_remote,
            required_french=required_french,
        )
    ]
    return out(list[JobOut], filtered[offset : offset + limit])


@router.get("/matches", response_model=list[MatchWithJob])
def list_matches(
    user: CurrentUser,
    db: DbSession,
    min_score: float = Query(0, ge=0, le=100),
    limit: int = Query(50, ge=1, le=200),
    city: str | None = None,
    cities: str | None = None,
    countries: str | None = None,
    config_id: uuid.UUID | None = None,
    french_only: bool = False,
    include_remote: bool = True,
    recompute: bool = False,
) -> list[MatchWithJob]:
    profile = get_active_profile(db, user.id)
    if profile is None:
        return []
    profile_id = profile.id

    target_countries, target_city_norms, _, required_french = _resolve_perimeter(
        db,
        user,
        config_id=config_id,
        countries=countries,
        cities=cities,
        city=city,
        french_only=french_only,
    )

    if recompute:
        # Aligne les matchs sur les offres réellement trouvées (scoring déterministe).
        jobs = list(db.scalars(select(Job).order_by(Job.first_seen_at.desc()).limit(1000)))
        perimeter_jobs = [
            job
            for job in jobs
            if _job_in_perimeter(
                job,
                target_countries=target_countries,
                target_city_norms=target_city_norms,
                include_remote=include_remote,
                required_french=required_french,
            )
        ]
        config = (
            criteria_service.get_config(db, user.id, config_id) if config_id is not None else None
        )
        job_service.ensure_matches(db, user=user, jobs=perimeter_jobs, config=config)

    stmt = select(JobMatch).where(JobMatch.profile_id == profile_id)
    if config_id is not None:
        stmt = stmt.where(JobMatch.search_config_id == config_id)
    matches = db.scalars(stmt.order_by(JobMatch.score.desc()).limit(500)).all()

    result: list[MatchWithJob] = []
    for match in matches:
        if float(match.score) < min_score:
            continue
        job = db.get(Job, match.job_id)
        if job is None:
            continue
        if not _job_in_perimeter(
            job,
            target_countries=target_countries,
            target_city_norms=target_city_norms,
            include_remote=include_remote,
            required_french=required_french,
        ):
            continue
        result.append(MatchWithJob(match=out(MatchOut, match), job=out(JobOut, job)))
        if len(result) >= limit:
            break
    return result


@router.post("/{job_id}/prepare")
async def prepare_job(
    job_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    languages: list[str] | None = Query(None),
) -> dict:
    """Valide une offre et génère CV + lettres (FR/ES/EN) en DOCX et PDF."""
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError("Offre introuvable.")
    return await document_service.prepare_documents_for_job(
        db, user=user, job=job, languages=languages
    )


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> JobDetail:
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError("Offre introuvable.")
    return out(JobDetail, job)


@router.get("/{job_id}/match", response_model=MatchOut | None)
def get_match(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MatchOut | None:
    if db.get(Job, job_id) is None:
        raise NotFoundError("Offre introuvable.")
    match = job_service.get_match_for_job(db, user=user, job_id=job_id)
    if match is None:
        return None
    return out(MatchOut, match)


@router.post("/{job_id}/rematch", response_model=MatchOut)
def rematch(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MatchOut:
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError("Offre introuvable.")
    match = job_service.rematch(db, user=user, job=job)
    return out(MatchOut, match)


@router.post("/import", response_model=JobDetail, status_code=status.HTTP_201_CREATED)
def import_job(payload: JobImportRequest, user: CurrentUser, db: DbSession) -> JobDetail:
    job = job_service.import_job(db, user=user, payload=payload)
    return out(JobDetail, job)
