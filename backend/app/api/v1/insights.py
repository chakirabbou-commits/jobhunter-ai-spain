"""Analyses d'aide à la candidature (inspirées des meilleurs outils du marché).

- `skills-gap` : compétences les plus demandées par les offres que le profil ne
  possède pas encore (agrégées depuis les matchs, calcul déterministe).
"""

from __future__ import annotations

import uuid
from collections import Counter

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.db.models import JobMatch
from app.matching.scoring import profile_skill_set
from app.matching.taxonomy import normalize_text
from app.services.profile_service import get_active_profile
from app.services.serializers import profile_to_schema

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/skills-gap")
def skills_gap(
    user: CurrentUser,
    db: DbSession,
    config_id: uuid.UUID | None = None,
    limit: int = Query(15, ge=1, le=50),
) -> dict:
    profile = get_active_profile(db, user.id)
    if profile is None:
        return {
            "total_matches": 0,
            "coverage": 0,
            "known_skills": [],
            "gaps": [],
        }

    stmt = select(JobMatch).where(JobMatch.profile_id == profile.id)
    if config_id is not None:
        stmt = stmt.where(JobMatch.search_config_id == config_id)
    matches = list(db.scalars(stmt.order_by(JobMatch.score.desc()).limit(300)).all())

    known = profile_skill_set(profile_to_schema(profile))
    missing: Counter[str] = Counter()
    for match in matches:
        for skill in match.missing_skills or []:
            key = normalize_text(str(skill))
            if key and key not in known:
                missing[key] += 1

    gaps = [{"skill": skill, "jobs": count} for skill, count in missing.most_common(limit)]

    total_required = sum(
        len(match.matched_skills or []) + len(match.missing_skills or []) for match in matches
    )
    total_matched = sum(len(match.matched_skills or []) for match in matches)
    coverage = round(100 * total_matched / total_required) if total_required else 0

    return {
        "total_matches": len(matches),
        "coverage": coverage,
        "known_skills": sorted(known)[:60],
        "gaps": gaps,
    }