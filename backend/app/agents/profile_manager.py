"""Agent 2 — PROFILE MANAGER (déterministe, sans LLM).

Valide et normalise les critères, calcule le diff, produit un résumé humain.
Le versionnement en base est assuré par `services.criteria_service`.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.schemas.criteria import SearchCriteria


class ProfileManagerAgent(BaseAgent):
    name = AgentName.PROFILE_MANAGER
    task = "profile_manager"
    system_prompt = prompts.PROFILE_MANAGER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        criteria = SearchCriteria.model_validate(payload.get("criteria") or {})
        previous = payload.get("previous")
        changes = self.diff(previous, criteria.model_dump()) if previous else []

        warnings: list[str] = []
        if criteria.require_french_market_link and criteria.french_requirement == "any":
            warnings.append(
                "Vous exigez un lien avec le marché français mais acceptez le français 'any' : "
                "le filtre entreprise restera prioritaire."
            )
        if criteria.min_match_score >= 85:
            warnings.append("Un seuil de compatibilité ≥ 85 peut éliminer des offres pertinentes.")

        return {
            "valid": True,
            "normalized_criteria": criteria.model_dump(mode="json"),
            "changes": changes,
            "warnings": warnings,
            "human_summary": self.summarize(criteria),
        }

    @staticmethod
    def diff(previous: dict[str, Any] | None, current: dict[str, Any]) -> list[dict[str, Any]]:
        if not previous:
            return []
        changes: list[dict[str, Any]] = []
        for key, value in current.items():
            old = previous.get(key)
            if old != value:
                changes.append({"field": key, "from": old, "to": value})
        return changes

    @staticmethod
    def summarize(criteria: SearchCriteria) -> str:
        cities = ", ".join(criteria.cities[:4]) or "toute l'Espagne"
        titles = ", ".join(criteria.job_titles[:3])
        french = {
            "required": "français obligatoire",
            "desired": "français souhaité",
            "any": "français indifférent",
        }[criteria.french_requirement]
        salary = (
            f"{criteria.salary_min or 0:,}–{criteria.salary_max or 0:,} €".replace(",", " ")
            if criteria.salary_min or criteria.salary_max
            else "salaire non filtré"
        )
        return (
            f"Recherche de {titles} à {cities} ({french}), {salary}, "
            f"publiées depuis {criteria.published_within_days} jours, "
            f"score minimum {criteria.min_match_score:.0f}/100."
        )
