"""Critères de recherche dynamiques et pondérations."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.agents.base import AgentContext
from app.agents.profile_manager import ProfileManagerAgent
from app.api.deps import CurrentUser, DbSession, out
from app.db.models import utcnow
from app.llm.budget import RunBudget
from app.llm.factory import build_provider
from app.schemas.api import (
    CriteriaUpdateRequest,
    CriteriaVersionOut,
    SearchConfigCreate,
    SearchConfigDetail,
    SearchConfigOut,
    WeightsOut,
)
from app.schemas.criteria import ScoringWeightsSchema
from app.services import audit, criteria_service

router = APIRouter(tags=["criteria"])


def _detail(config, criteria) -> SearchConfigDetail:
    base = out(SearchConfigOut, config)
    return SearchConfigDetail(**base.model_dump(), criteria=criteria)


@router.get("/search-configs", response_model=list[SearchConfigOut])
def list_search_configs(user: CurrentUser, db: DbSession) -> list[SearchConfigOut]:
    return out(list[SearchConfigOut], criteria_service.list_configs(db, user.id))


@router.post("/search-configs", response_model=SearchConfigDetail, status_code=status.HTTP_201_CREATED)
def create_search_config(
    payload: SearchConfigCreate, user: CurrentUser, db: DbSession
) -> SearchConfigDetail:
    config = criteria_service.create_config(
        db,
        user=user,
        name=payload.name,
        description=payload.description,
        criteria=payload.criteria,
    )
    audit.log(db, user_id=user.id, action="criteria.create", entity="search_config", entity_id=config.id)
    db.commit()
    db.refresh(config)
    return _detail(config, payload.criteria)


@router.get("/search-configs/{config_id}", response_model=SearchConfigDetail)
def get_search_config(config_id: uuid.UUID, user: CurrentUser, db: DbSession) -> SearchConfigDetail:
    config = criteria_service.get_config(db, user.id, config_id)
    criteria = criteria_service.get_current_criteria(db, config)
    return _detail(config, criteria)


@router.put("/search-configs/{config_id}/criteria", response_model=CriteriaVersionOut)
async def update_criteria(
    config_id: uuid.UUID,
    payload: CriteriaUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> CriteriaVersionOut:
    config = criteria_service.get_config(db, user.id, config_id)
    previous = criteria_service.get_current_criteria(db, config).model_dump(mode="json")

    ctx = AgentContext(provider=build_provider(force_mock=True), budget=RunBudget())
    result = await ProfileManagerAgent().run(
        {"criteria": payload.criteria.model_dump(mode="json"), "previous": previous}, ctx
    )
    normalized = type(payload.criteria).model_validate(result["normalized_criteria"])

    version = criteria_service.update_criteria(
        db,
        config=config,
        criteria=normalized,
        user_id=user.id,
        reason=payload.change_reason or "; ".join(
            f"{c['field']} modifié" for c in result.get("changes", [])
        ) or "Mise à jour",
    )
    audit.log(
        db,
        user_id=user.id,
        action="criteria.update",
        entity="search_config",
        entity_id=config.id,
        payload={"version": version.version, "changes": result.get("changes", [])},
    )
    db.commit()
    db.refresh(version)
    return out(CriteriaVersionOut, version)


@router.get("/search-configs/{config_id}/versions", response_model=list[CriteriaVersionOut])
def list_versions(config_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[CriteriaVersionOut]:
    config = criteria_service.get_config(db, user.id, config_id)
    return out(list[CriteriaVersionOut], criteria_service.list_versions(db, config))


@router.delete("/search-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_config(config_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    config = criteria_service.get_config(db, user.id, config_id)
    config.is_active = False
    config.updated_at = utcnow()
    audit.log(db, user_id=user.id, action="criteria.deactivate", entity="search_config", entity_id=config.id)
    db.commit()


# --------------------------------------------------------------------------- #
# Pondérations
# --------------------------------------------------------------------------- #
@router.get("/scoring-weights", response_model=WeightsOut)
def get_weights(user: CurrentUser, db: DbSession) -> WeightsOut:
    weights = criteria_service.get_weights(db, user.id)
    db.commit()
    return out(WeightsOut, weights)


@router.put("/scoring-weights", response_model=WeightsOut)
def update_weights(payload: ScoringWeightsSchema, user: CurrentUser, db: DbSession) -> WeightsOut:
    weights = criteria_service.update_weights(db, user.id, payload)
    audit.log(
        db,
        user_id=user.id,
        action="weights.update",
        entity="scoring_weights",
        entity_id=weights.id,
        payload=payload.model_dump(),
    )
    db.commit()
    db.refresh(weights)
    return out(WeightsOut, weights)
