"""Sélection du fournisseur LLM.

- `mock` : heuristiques déterministes, aucun réseau, aucun coût ;
- `live` : TokenHarbor (défaut) ou DeepSeek, deux passerelles compatibles OpenAI.

En mode live, un repli déterministe est conservé : si le fournisseur est
injoignable (réseau, quota), l'agent continue avec le mock au lieu de casser
l'import de CV ou la recherche. La réponse indique le repli dans `meta`.
"""

from __future__ import annotations

import logging
from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.core.errors import LLMUnavailableError
from app.llm.deepseek import DeepSeekProvider
from app.llm.mock import MockProvider
from app.llm.provider import LLMProvider, LLMResult

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class FallbackProvider(LLMProvider):
    """Essaie le fournisseur live, retombe sur le mock en cas d'échec."""

    def __init__(self, primary: LLMProvider, fallback: LLMProvider | None = None) -> None:
        self.primary = primary
        self.fallback = fallback or MockProvider()
        self.name = primary.name
        self.model = primary.model
        self.base_url = getattr(primary, "base_url", "")

    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        payload: dict[str, Any],
        output_model: type[T],
    ) -> LLMResult:
        try:
            return await self.primary.complete_json(
                task=task, system=system, payload=payload, output_model=output_model
            )
        except Exception as exc:  # noqa: BLE001 - résilience volontaire
            logger.warning("%s indisponible (%s) : repli déterministe sur %s", self.primary.name, exc, task)
            result = await self.fallback.complete_json(
                task=task, system=system, payload=payload, output_model=output_model
            )
            result.meta = {**result.meta, "fallback": True, "fallback_reason": str(exc)[:200]}
            return result

    async def complete_text(
        self, *, task: str, system: str, payload: dict[str, Any]
    ) -> LLMResult:
        try:
            return await self.primary.complete_text(task=task, system=system, payload=payload)
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s indisponible (%s) : repli déterministe sur %s", self.primary.name, exc, task)
            result = await self.fallback.complete_text(task=task, system=system, payload=payload)
            result.meta = {**result.meta, "fallback": True, "fallback_reason": str(exc)[:200]}
            return result


def build_provider(
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    provider: str | None = None,
    force_mock: bool = False,
    with_fallback: bool = True,
) -> LLMProvider:
    """Construit le provider selon `LLM_MODE` et `LLM_PROVIDER`."""
    if force_mock or not settings.use_live_llm:
        return MockProvider()

    name = (provider or settings.llm_provider or "tokenharbor").lower()
    try:
        primary = DeepSeekProvider(
            api_key=api_key,
            base_url=base_url,
            model=model,
            provider_name=name,
        )
    except LLMUnavailableError:
        logger.warning("%s sans clé API : repli sur le mode mock.", name)
        return MockProvider()

    return FallbackProvider(primary) if with_fallback else primary