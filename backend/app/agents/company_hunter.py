"""Agent 3 — COMPANY HUNTER.

Garde-fou central : une entreprise n'est jamais marquée « vérifiée »
sans preuve sourcée.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.matching import taxonomy
from app.schemas.agents import CompanyHunterOutput


class CompanyHunterAgent(BaseAgent):
    name = AgentName.COMPANY_HUNTER
    task = "company_hunter"
    system_prompt = prompts.COMPANY_HUNTER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        samples = payload.get("job_samples") or []
        # Réduction de coût : on ne sollicite le LLM que sur des signaux utiles.
        candidates = [
            {
                **sample,
                "description": str(sample.get("description", ""))[:600],
            }
            for sample in samples
            if taxonomy.french_requirement_level(str(sample.get("description", "")))[1]
            or "franc" in taxonomy.normalize_text(str(sample.get("company_name", "")))
        ]

        data, _ = await self._ask(
            {
                "output_language": "fr",
                "criteria": payload.get("criteria", {}),
                "job_samples": candidates[:20],
                "existing_companies": payload.get("existing_companies", [])[:20],
            },
            ctx,
            CompanyHunterOutput,
        )

        output = CompanyHunterOutput.model_validate(data)

        for company in output.companies:
            company.confidence = max(0, min(100, company.confidence))
            has_evidence = bool(company.evidence and any(e.quote for e in company.evidence))
            if not has_evidence:
                company.status = "unverified"
                company.confidence = min(company.confidence, 30)
            elif company.confidence >= 70:
                company.status = "verified"
            elif company.confidence >= 50:
                company.status = "inferred"
            else:
                company.status = "unverified"

        return output.model_dump(mode="json")
