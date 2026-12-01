"""Agent 8 — COVER LETTER AGENT."""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent, trim_job
from app.agents import prompts
from app.db.models import AgentName
from app.schemas.agents import CoverLetterOutput


class CoverLetterAgent(BaseAgent):
    name = AgentName.COVER_LETTER
    task = "cover_letter"
    system_prompt = prompts.COVER_LETTER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        language = payload.get("language") or "es"
        data, _ = await self._ask(
            {
                "output_language": language,
                "profile": payload.get("profile") or {},
                "job": trim_job(payload.get("job") or {}, 2000),
                "company": payload.get("company") or {},
                "tone": "professionnel, concret, sans formule creuse",
            },
            ctx,
            CoverLetterOutput,
        )
        letter = CoverLetterOutput.model_validate(data)
        if not letter.body.strip():
            # Réponse LLM vide : on garantit une lettre complète et factuelle.
            from app.llm.mock import MockProvider

            fallback = await MockProvider().complete_json(
                task=self.task,
                system=self.system_prompt,
                payload=payload,
                output_model=CoverLetterOutput,
            )
            letter = CoverLetterOutput.model_validate(fallback.data)
            letter.warnings.append(
                "Corps de lettre généré par le moteur déterministe (réponse LLM vide)."
            )
        letter.language = language  # type: ignore[assignment]
        letter.word_count = len(letter.body.split())
        if not letter.subject_line:
            title = (payload.get("job") or {}).get("title", "poste")
            letter.subject_line = f"Candidature — {title}"
        return letter.model_dump(mode="json")
