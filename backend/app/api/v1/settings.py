"""Réglages — fournisseur LLM (clé chiffrée) et garde-fous des agents."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.db.models import ProviderSetting, utcnow
from app.schemas.api import AgentSettings, AgentSettingsUpdate, LlmSettingsOut, LlmSettingsUpdate
from app.services import audit
from app.services.run_service import resolve_provider

router = APIRouter(prefix="/settings", tags=["settings"])


# --------------------------------------------------------------------------- #
# Fournisseur LLM
# --------------------------------------------------------------------------- #
def _get_provider_row(db: DbSession, user_id) -> ProviderSetting | None:
    return db.scalar(
        select(ProviderSetting).where(
            ProviderSetting.user_id == user_id,
            ProviderSetting.provider == "tokenharbor",
        )
    )


def _to_llm_out(row: ProviderSetting | None) -> LlmSettingsOut:
    if row is None:
        return LlmSettingsOut(
            mode=settings.llm_mode,
            provider=settings.llm_provider,
            model=(
                settings.tokenharbor_model
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_model
            ),
            base_url=(
                settings.tokenharbor_base_url
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_base_url
            ),
            api_key_masked=mask_secret(
                settings.tokenharbor_api_key
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_api_key
            ),
            monthly_budget_usd=(
                settings.tokenharbor_monthly_budget_usd
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_monthly_budget_usd
            ),
            is_active=settings.llm_mode == "mock"
            or bool(
                settings.tokenharbor_api_key
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_api_key
            ),
        )

    masked = None
    if row.api_key_enc:
        try:
            masked = mask_secret(decrypt_secret(row.api_key_enc))
        except ValueError:
            masked = "clé illisible"
    default_base = (
        settings.tokenharbor_base_url
        if row.provider == "tokenharbor"
        else settings.deepseek_base_url
    )
    return LlmSettingsOut(
        mode=settings.llm_mode,
        provider=row.provider,
        model=row.model,
        base_url=row.base_url or default_base,
        api_key_masked=masked,
        monthly_budget_usd=float(row.monthly_budget_usd),
        is_active=settings.llm_mode == "mock" or bool(row.is_active and row.api_key_enc),
    )


@router.get("/llm", response_model=LlmSettingsOut)
def get_llm_settings(user: CurrentUser, db: DbSession) -> LlmSettingsOut:
    return _to_llm_out(_get_provider_row(db, user.id))


@router.put("/llm", response_model=LlmSettingsOut)
def update_llm_settings(
    payload: LlmSettingsUpdate, user: CurrentUser, db: DbSession
) -> LlmSettingsOut:
    row = _get_provider_row(db, user.id)
    if row is None:
        row = ProviderSetting(
            user_id=user.id,
            provider="tokenharbor",
            model=settings.tokenharbor_model
            if settings.llm_provider == "tokenharbor"
            else settings.deepseek_model,
            base_url=settings.tokenharbor_base_url
            if settings.llm_provider == "tokenharbor"
            else settings.deepseek_base_url,
        )
        db.add(row)
        db.flush()

    key_updated = False
    if payload.api_key is not None:
        api_key = payload.api_key.strip()
        if api_key:
            row.api_key_enc = encrypt_secret(api_key)
            key_updated = True
        else:
            row.api_key_enc = None
            key_updated = True
    if payload.model is not None and payload.model.strip():
        row.model = payload.model.strip()
    if payload.base_url is not None:
        row.base_url = payload.base_url.strip().rstrip("/") or None
    if payload.monthly_budget_usd is not None:
        row.monthly_budget_usd = payload.monthly_budget_usd
    row.is_active = bool(row.api_key_enc)
    row.last_checked_at = utcnow()

    audit.log(
        db,
        user_id=user.id,
        action="settings.llm_update",
        entity="provider_setting",
        entity_id=row.id,
        payload={
            "api_key_updated": key_updated,
            "model": row.model,
            "base_url": row.base_url,
            "monthly_budget_usd": float(row.monthly_budget_usd),
        },
    )
    db.commit()
    db.refresh(row)
    return _to_llm_out(row)


@router.post("/llm/test")
async def test_llm_connection(user: CurrentUser, db: DbSession) -> dict[str, Any]:
    """Test court (1 appel). La clé n'est jamais renvoyée au client."""
    started = time.perf_counter()
    try:
        provider = resolve_provider(db, user)
        # Le test doit parler au vrai fournisseur, pas au repli mock.
        provider = getattr(provider, "primary", provider)
        result = await provider.complete_text(
            task="settings_test",
            system="Réponds uniquement par le mot OK.",
            payload={"ping": True},
        )
    except Exception as exc:  # noqa: BLE001 - le test doit toujours répondre
        return {
            "ok": False,
            "provider": settings.llm_provider,
            "model": (
                settings.tokenharbor_model
                if settings.llm_provider == "tokenharbor"
                else settings.deepseek_model
            ),
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "error": str(exc)[:500],
        }

    return {
        "ok": True,
        "provider": result.provider,
        "model": result.model,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "error": None,
    }


# --------------------------------------------------------------------------- #
# Garde-fous des agents
# --------------------------------------------------------------------------- #
def _agent_settings(user) -> AgentSettings:
    defaults = AgentSettings(llm_mode=settings.llm_mode).model_dump()
    stored = user.agent_settings or {}
    return AgentSettings.model_validate({**defaults, **stored})


@router.get("/agents", response_model=AgentSettings)
def get_agent_settings(user: CurrentUser) -> AgentSettings:
    return _agent_settings(user)


@router.put("/agents", response_model=AgentSettings)
def update_agent_settings(
    payload: AgentSettingsUpdate, user: CurrentUser, db: DbSession
) -> AgentSettings:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    # Nouvelle dict : SQLAlchemy détecte le changement sur la colonne JSON.
    user.agent_settings = {**(user.agent_settings or {}), **updates}
    audit.log(
        db,
        user_id=user.id,
        action="settings.agents_update",
        entity="user",
        entity_id=user.id,
        payload=updates,
    )
    db.commit()
    db.refresh(user)
    return _agent_settings(user)
