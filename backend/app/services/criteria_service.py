"""Service critères de recherche et pondérations (versionnés)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import CriteriaVersion, ScoringWeights, SearchConfig, User
from app.schemas.criteria import (
    DEFAULT_CRITERIA,
    ScoringWeightsSchema,
    SearchCriteria,
)


def list_configs(db: Session, user_id: uuid.UUID) -> list[SearchConfig]:
    return list(
        db.scalars(
            select(SearchConfig)
            .where(SearchConfig.user_id == user_id)
            .order_by(SearchConfig.created_at.desc())
        )
    )


def get_config(db: Session, user_id: uuid.UUID, config_id: uuid.UUID) -> SearchConfig:
    config = db.scalar(
        select(SearchConfig).where(SearchConfig.id == config_id, SearchConfig.user_id == user_id)
    )
    if config is None:
        raise NotFoundError("Profil de recherche introuvable.")
    return config


def create_config(
    db: Session,
    *,
    user: User,
    name: str,
    description: str | None,
    criteria: SearchCriteria,
) -> SearchConfig:
    config = SearchConfig(
        user_id=user.id,
        name=name,
        description=description,
        current_version=1,
    )
    db.add(config)
    db.flush()
    db.add(
        CriteriaVersion(
            search_config_id=config.id,
            version=1,
            criteria=criteria.model_dump(mode="json"),
            change_reason="Création",
            changed_by=user.id,
        )
    )
    db.flush()
    return config


def get_or_create_default(db: Session, user: User) -> SearchConfig:
    configs = list_configs(db, user.id)
    if configs:
        return configs[0]
    return create_config(
        db,
        user=user,
        name="Recherche principale",
        description="Profil de recherche créé automatiquement.",
        criteria=DEFAULT_CRITERIA,
    )


def get_current_criteria(db: Session, config: SearchConfig) -> SearchCriteria:
    version = db.scalar(
        select(CriteriaVersion)
        .where(CriteriaVersion.search_config_id == config.id)
        .order_by(CriteriaVersion.version.desc())
    )
    if version is None:
        return DEFAULT_CRITERIA
    return SearchCriteria.model_validate(version.criteria)


def get_version_row(db: Session, config: SearchConfig) -> CriteriaVersion | None:
    return db.scalar(
        select(CriteriaVersion)
        .where(CriteriaVersion.search_config_id == config.id)
        .order_by(CriteriaVersion.version.desc())
    )


def update_criteria(
    db: Session,
    *,
    config: SearchConfig,
    criteria: SearchCriteria,
    user_id: uuid.UUID,
    reason: str | None,
) -> CriteriaVersion:
    config.current_version += 1
    version = CriteriaVersion(
        search_config_id=config.id,
        version=config.current_version,
        criteria=criteria.model_dump(mode="json"),
        change_reason=reason,
        changed_by=user_id,
    )
    db.add(version)
    db.flush()
    return version


def list_versions(db: Session, config: SearchConfig) -> list[CriteriaVersion]:
    return list(
        db.scalars(
            select(CriteriaVersion)
            .where(CriteriaVersion.search_config_id == config.id)
            .order_by(CriteriaVersion.version.desc())
        )
    )


def get_weights(db: Session, user_id: uuid.UUID) -> ScoringWeights:
    weights = db.scalar(select(ScoringWeights).where(ScoringWeights.user_id == user_id))
    if weights is None:
        weights = ScoringWeights(user_id=user_id)
        db.add(weights)
        db.flush()
    return weights


def update_weights(
    db: Session, user_id: uuid.UUID, payload: ScoringWeightsSchema
) -> ScoringWeights:
    weights = get_weights(db, user_id)
    for field, value in payload.model_dump().items():
        setattr(weights, field, value)
    db.flush()
    return weights
