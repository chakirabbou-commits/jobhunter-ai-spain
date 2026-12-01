"""Service offres : import assisté et recalcul de score."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Job, JobMatch, JobStatus, Recommendation, User, utcnow
from app.ingestion.manual import ManualSource
from app.matching.scoring import fallback_rationale, score_job
from app.schemas.agents import NormalizedJob
from app.schemas.api import JobImportRequest
from app.services.criteria_service import get_current_criteria, get_or_create_default, get_weights
from app.services.profile_service import require_active_profile
from app.services.run_service import _persist_jobs
from app.services.serializers import profile_to_schema


def import_job(db: Session, *, user: User, payload: JobImportRequest) -> Job:
    normalized = ManualSource().import_one(payload.model_dump(mode="json"))
    mapping = _persist_jobs(db, [normalized.model_dump(mode="json")], {})
    job = mapping.get(normalized.source_url)
    if job is None:
        raise NotFoundError("Import impossible.")
    job.status = JobStatus.VERIFIED
    job.last_verified_at = utcnow()
    db.commit()
    db.refresh(job)
    return job


def job_to_normalized(job: Job) -> NormalizedJob:
    return NormalizedJob(
        external_id=job.external_id,
        source=job.source,
        source_url=job.source_url,
        title=job.title,
        company_name=job.company_name_raw,
        city=job.city,
        province=job.province,
        country=job.country,
        published_at=job.published_at,
        description=job.description,
        skills=list(job.skills or []),
        software=list(job.software or []),
        languages=list(job.languages or []),
        experience_years_min=float(job.experience_years_min) if job.experience_years_min else None,
        seniority=job.seniority,
        salary_min=float(job.salary_min) if job.salary_min else None,
        salary_max=float(job.salary_max) if job.salary_max else None,
        currency=job.currency,
        contract_type=job.contract_type,
        remote_type=job.remote_type.value if job.remote_type else None,
        sector=job.sector,
        french_required=job.french_required,
        french_desired=job.french_desired,
        language_of_posting=job.language_of_posting,
    )


def rematch(db: Session, *, user: User, job: Job) -> JobMatch:
    profile_row = require_active_profile(db, user.id)
    profile = profile_to_schema(profile_row)
    config = get_or_create_default(db, user)
    criteria = get_current_criteria(db, config)
    weights = get_weights(db, user.id).as_dict()

    normalized = job_to_normalized(job)
    result = score_job(profile, normalized, criteria, weights)

    match = db.scalar(
        select(JobMatch).where(
            JobMatch.job_id == job.id,
            JobMatch.profile_id == profile_row.id,
            JobMatch.search_config_id == config.id,
        )
    )
    if match is None:
        match = JobMatch(job_id=job.id, profile_id=profile_row.id, search_config_id=config.id)
        db.add(match)

    _apply_match(match, result, normalized)
    db.commit()
    db.refresh(match)
    return match


def _apply_match(match: JobMatch, result: dict, normalized: NormalizedJob) -> None:
    match.score = result["score"]
    match.subscores = result["subscores"]
    match.weights_snapshot = result["weights_snapshot"]
    match.matched_skills = result["matched_skills"]
    match.missing_skills = result["missing_skills"]
    match.strengths = result["strengths"]
    match.weaknesses = result["weaknesses"]
    match.rationale = fallback_rationale(normalized, result)
    match.recommendation = Recommendation(result["recommendation"])
    match.score_flags = result.get("language_flags", [])


def ensure_matches(
    db: Session, *, user: User, jobs: list[Job], config=None
) -> dict[uuid.UUID, JobMatch]:
    """Recalcule les matchs des offres fournies avec les critères courants.

    Utilisé par la page Matching pour rester aligné sur les offres réellement
    trouvées (scoring déterministe, aucun appel LLM).
    """
    profile_row = require_active_profile(db, user.id)
    profile = profile_to_schema(profile_row)
    config = config or get_or_create_default(db, user)
    criteria = get_current_criteria(db, config)
    weights = get_weights(db, user.id).as_dict()

    existing = {
        match.job_id: match
        for match in db.scalars(
            select(JobMatch).where(
                JobMatch.profile_id == profile_row.id,
                JobMatch.search_config_id == config.id,
            )
        )
    }

    result_map: dict[uuid.UUID, JobMatch] = {}
    for job in jobs:
        normalized = job_to_normalized(job)
        scoring = score_job(profile, normalized, criteria, weights)
        match = existing.get(job.id)
        if match is None:
            match = JobMatch(job_id=job.id, profile_id=profile_row.id, search_config_id=config.id)
            db.add(match)
        _apply_match(match, scoring, normalized)
        result_map[job.id] = match

    db.commit()
    return result_map


def get_match_for_job(db: Session, *, user: User, job_id: uuid.UUID) -> JobMatch | None:
    profile_row = require_active_profile(db, user.id)
    return db.scalar(
        select(JobMatch)
        .where(JobMatch.job_id == job_id, JobMatch.profile_id == profile_row.id)
        .order_by(JobMatch.created_at.desc())
    )
