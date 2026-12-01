"""Socle commun des agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel

from app.db.models import AgentName
from app.llm.budget import RunBudget
from app.llm.provider import LLMProvider, LLMResult

T = TypeVar("T", bound=BaseModel)


@dataclass
class AgentContext:
    """Contexte d'exécution partagé (provider + budget)."""

    provider: LLMProvider
    budget: RunBudget

    async def ask(
        self,
        *,
        task: str,
        system: str,
        payload: dict[str, Any],
        output_model: type[T],
    ) -> tuple[dict[str, Any], LLMResult]:
        self.budget.ensure_capacity()
        result = await self.provider.complete_json(
            task=task, system=system, payload=payload, output_model=output_model
        )
        self.budget.record(result)
        return result.data, result


class BaseAgent(ABC):
    name: AgentName
    task: str
    system_prompt: str

    async def _ask(
        self,
        payload: dict[str, Any],
        ctx: AgentContext,
        output_model: type[T],
    ) -> tuple[dict[str, Any], LLMResult]:
        return await ctx.ask(
            task=self.task,
            system=self.system_prompt,
            payload=payload,
            output_model=output_model,
        )

    @abstractmethod
    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        ...


def trim_job(job: dict[str, Any], limit: int = 3500) -> dict[str, Any]:
    """Réduit la description envoyée au LLM (les offres ATS sont parfois énormes).

    Le scoring déterministe utilise toujours le texte complet ; seul le payload
    LLM est tronqué, ce qui évite de dépasser le budget de tokens.
    """
    data = dict(job)
    description = str(data.get("description") or "")
    if len(description) > limit:
        data["description"] = description[:limit].rstrip() + " …"
    return data
