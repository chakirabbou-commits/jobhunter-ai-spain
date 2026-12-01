"""Profil professionnel."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, out
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services import audit, profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


def _out(profile) -> ProfileOut:
    data = out(ProfileOut, profile)
    data.full_name = (profile.contact or {}).get("full_name")
    return data


@router.get("", response_model=ProfileOut)
def get_profile(user: CurrentUser, db: DbSession) -> ProfileOut:
    profile = profile_service.require_active_profile(db, user.id)
    return _out(profile)


@router.patch("", response_model=ProfileOut)
def update_profile(payload: ProfileUpdate, user: CurrentUser, db: DbSession) -> ProfileOut:
    profile = profile_service.require_active_profile(db, user.id)
    profile_service.update_manual(db, profile, payload)
    audit.log(
        db,
        user_id=user.id,
        action="profile.update",
        entity="profile",
        entity_id=profile.id,
        payload={"fields": list(payload.model_dump(exclude_none=True).keys())},
    )
    db.commit()
    db.refresh(profile)
    return _out(profile)


@router.post("/validate", response_model=ProfileOut)
def validate_profile(user: CurrentUser, db: DbSession) -> ProfileOut:
    profile = profile_service.require_active_profile(db, user.id)
    profile_service.validate(db, profile)
    audit.log(
        db, user_id=user.id, action="profile.validate", entity="profile", entity_id=profile.id
    )
    db.commit()
    db.refresh(profile)
    return _out(profile)


@router.get("/versions")
def profile_versions(user: CurrentUser, db: DbSession) -> list[dict]:
    """MVP : une seule ligne de profil est conservée, avec compteur de version."""
    profile = profile_service.require_active_profile(db, user.id)
    return [
        {
            "version": profile.version,
            "updated_at": profile.updated_at.isoformat(),
            "validated_by_user": profile.validated_by_user,
        }
    ]
