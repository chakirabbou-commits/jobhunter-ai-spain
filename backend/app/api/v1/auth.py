"""Authentification et droits RGPD."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import Application, Document, Profile, SearchConfig, User, utcnow
from app.documents.storage import resolve_storage_path
from app.schemas.api import RegisterRequest, Token, UserOut
from app.services import audit
from app.services.criteria_service import list_configs

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> UserOut:
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise ConflictError("Un compte existe déjà avec cet e-mail.")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return out(UserOut, user)


@router.post("/login", response_model=Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbSession,
) -> Token:
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user.last_login_at = utcnow()
    db.commit()
    return Token(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return out(UserOut, user)


# --------------------------------------------------------------------------- #
# RGPD
# --------------------------------------------------------------------------- #
me_router = APIRouter(tags=["rgpd"])


@me_router.get("/me/export")
def export_data(user: CurrentUser, db: DbSession) -> dict:
    """Portabilité : export JSON des données de l'utilisateur."""
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id, Profile.is_active.is_(True)))
    configs = list_configs(db, user.id)
    documents = db.scalars(select(Document).where(Document.user_id == user.id)).all()
    applications = db.scalars(select(Application).where(Application.user_id == user.id)).all()
    return {
        "user": {"id": str(user.id), "email": user.email, "full_name": user.full_name},
        "profile": {
            "headline": profile.headline if profile else None,
            "experiences": profile.experiences if profile else [],
            "skills": profile.skills if profile else {},
            "languages": profile.languages if profile else [],
            "contact": profile.contact if profile else {},
        },
        "search_configs": [{"id": str(c.id), "name": c.name, "version": c.current_version} for c in configs],
        "documents": [
            {"id": str(d.id), "kind": d.kind.value, "language": d.language, "created_at": d.created_at.isoformat()}
            for d in documents
        ],
        "applications": [
            {"id": str(a.id), "job_id": str(a.job_id), "status": a.status.value} for a in applications
        ],
    }


@me_router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: CurrentUser, db: DbSession) -> None:
    """Droit à l'effacement : supprime fichiers et données en cascade."""
    user_id = user.id
    paths: list[str] = []
    documents = db.scalars(select(Document).where(Document.user_id == user_id)).all()
    paths.extend(d.file_path for d in documents if d.file_path)
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile and profile.original_cv_path:
        paths.append(profile.original_cv_path)

    audit.log(
        db,
        user_id=user_id,
        action="account.delete",
        entity="user",
        entity_id=user_id,
        payload={"documents": len(documents)},
    )
    db.delete(user)
    db.commit()

    for relative in paths:
        try:
            resolve_storage_path(relative).unlink(missing_ok=True)
        except (ValueError, OSError):
            continue
