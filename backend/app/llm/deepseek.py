"""Fournisseur LLM compatible OpenAI (TokenHarbor par défaut, DeepSeek en option).

Documentation DeepSeek : https://api-docs.deepseek.com/
- endpoint : POST {base_url}/chat/completions
- mode JSON : response_format={"type": "json_object"}

Le même client sert TokenHarbor (passerelle compatible OpenAI) et DeepSeek :
seuls `base_url`, `model`, la clé et les tarifs changent.

Sécurité : la clé n'est jamais journalisée ni renvoyée au client.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.errors import LLMUnavailableError
from app.llm.provider import LLMProvider, LLMResult

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Tarifs indicatifs deepseek-chat (USD / million de tokens).
# À ajuster si la grille tarifaire évolue. TokenHarbor utilise 0 par défaut faute
# de grille publique, ce qui évite d'afficher un coût inventé.
PRICE_INPUT_PER_M = 0.27
PRICE_OUTPUT_PER_M = 1.10


class DeepSeekProvider(LLMProvider):
    """Client OpenAI-compatible (TokenHarbor ou DeepSeek)."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        provider_name: str = "deepseek",
        price_input_per_m: float | None = None,
        price_output_per_m: float | None = None,
        timeout: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self.name = provider_name
        is_tokenharbor = provider_name == "tokenharbor"
        self.api_key = api_key or (
            settings.tokenharbor_api_key if is_tokenharbor else settings.deepseek_api_key
        )
        default_base = (
            settings.tokenharbor_base_url if is_tokenharbor else settings.deepseek_base_url
        )
        default_model = (
            settings.tokenharbor_model if is_tokenharbor else settings.deepseek_model
        )
        self.base_url = (base_url or default_base).rstrip("/")
        self.model = model or default_model
        self.price_in = (
            price_input_per_m
            if price_input_per_m is not None
            else (0.0 if is_tokenharbor else PRICE_INPUT_PER_M)
        )
        self.price_out = (
            price_output_per_m
            if price_output_per_m is not None
            else (0.0 if is_tokenharbor else PRICE_OUTPUT_PER_M)
        )
        self.timeout = timeout or settings.llm_timeout_seconds
        self.max_retries = max_retries or settings.llm_max_retries
        self._model_checked = False
        if not self.api_key:
            raise LLMUnavailableError(
                f"{provider_name.upper()}_API_KEY manquante : impossible d'utiliser LLM_MODE=live."
            )

    def _estimate_cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in / 1_000_000) * self.price_in + (tokens_out / 1_000_000) * self.price_out

    async def _ensure_model_valid(self) -> None:
        """TokenHarbor : si un libellé a été saisi au lieu de l'ID, on le corrige."""
        if self.name != "tokenharbor" or self._model_checked:
            return
        self._model_checked = True
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                if response.status_code != 200:
                    return
                items = response.json().get("data", [])
        except Exception:  # noqa: BLE001 - ne bloque pas l'appel principal
            return

        if any(str(item.get("id")) == self.model for item in items):
            return

        def norm(value: Any) -> str:
            return re.sub(r"[^a-z0-9]", "", str(value or "").lower())

        wanted = norm(self.model)
        for item in items:
            if norm(item.get("id")) == wanted or norm(item.get("label")) == wanted:
                logger.info("Modèle TokenHarbor résolu : %s → %s", self.model, item.get("id"))
                self.model = str(item.get("id"))
                return

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_error: Exception | None = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(self.max_retries):
                try:
                    response = await client.post(
                        f"{self.base_url}/chat/completions", headers=headers, json=body
                    )
                    if response.status_code in (429, 500, 502, 503, 504):
                        raise httpx.HTTPStatusError(
                            f"HTTP {response.status_code}", request=response.request, response=response
                        )
                    response.raise_for_status()
                    return response.json()
                except (httpx.HTTPError, httpx.TimeoutException) as exc:
                    last_error = exc
                    wait = 2**attempt
                    logger.warning(
                        "%s tentative %s échouée (%s), retry dans %ss",
                        self.name,
                        attempt + 1,
                        exc,
                        wait,
                    )
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(wait)
        raise LLMUnavailableError(
            f"{self.name} injoignable après {self.max_retries} tentatives: {last_error}"
        )

    def _build_messages(self, system: str, payload: dict[str, Any]) -> list[dict[str, str]]:
        user_content = (
            "Voici les données d'entrée (JSON). Réponds uniquement avec un objet JSON "
            "conforme au schéma demandé.\n\n"
            + json.dumps(payload, ensure_ascii=False, default=str)
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ]

    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        payload: dict[str, Any],
        output_model: type[T],
    ) -> LLMResult:
        await self._ensure_model_valid()
        body = {
            "model": self.model,
            "messages": self._build_messages(system, payload),
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "max_tokens": settings.llm_max_output_tokens,
        }
        data = await self._post(body)
        usage = data.get("usage", {})
        tokens_in = int(usage.get("prompt_tokens", 0))
        tokens_out = int(usage.get("completion_tokens", 0))
        content = data["choices"][0]["message"]["content"]

        try:
            parsed = output_model.model_validate_json(content)
        except (ValidationError, ValueError) as exc:
            logger.error("Réponse LLM invalide pour la tâche %s: %s", task, exc)
            raise LLMUnavailableError(f"Réponse LLM non conforme au schéma ({task}).") from exc

        return LLMResult(
            data=parsed.model_dump(mode="json"),
            provider=self.name,
            model=self.model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self._estimate_cost(tokens_in, tokens_out),
            raw=content,
        )

    async def complete_text(self, *, task: str, system: str, payload: dict[str, Any]) -> LLMResult:
        await self._ensure_model_valid()
        body = {
            "model": self.model,
            "messages": self._build_messages(system, payload),
            "temperature": 0.3,
            "max_tokens": 2048,
        }
        data = await self._post(body)
        usage = data.get("usage", {})
        tokens_in = int(usage.get("prompt_tokens", 0))
        tokens_out = int(usage.get("completion_tokens", 0))
        return LLMResult(
            data={"text": data["choices"][0]["message"]["content"]},
            provider=self.name,
            model=self.model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self._estimate_cost(tokens_in, tokens_out),
        )
