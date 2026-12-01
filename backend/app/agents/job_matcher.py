"""Agent 5 — JOB MATCHER.

Le score est calculé par `matching.scoring` (déterministe).
Le LLM ne produit que la justification et la recommandation textuelle.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent, trim_job
from app.agents import prompts
from app.core.config import settings
from app.db.models import AgentName
from app.matching.scoring import (
    DEFAULT_WEIGHTS,
    fallback_rationale,
    profile_skill_set,
    profile_software_set,
    score_job,
)
from app.schemas.agents import MatchJustification, NormalizedJob
from app.schemas.criteria import SearchCriteria
from app.schemas.profile import StructuredProfile


class JobMatcherAgent(BaseAgent):
    name = AgentName.JOB_MATCHER
    task = "job_matcher"
    system_prompt = prompts.JOB_MATCHER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        profile = StructuredProfile.model_validate(payload.get("profile") or {})
        criteria = SearchCriteria.model_validate(payload.get("criteria") or {})
        weights = {**DEFAULT_WEIGHTS, **(payload.get("weights") or {})}
        jobs = payload.get("jobs", [])[: int(payload.get("max_jobs") or settings.max_jobs_per_run)]

        # Minimisation RGPD : le LLM ne reçoit aucun identifiant personnel.
        digest = {
            "years_experience": profile.years_experience_total,
            "skills": sorted(profile_skill_set(profile)),
            "software": sorted(profile_software_set(profile)),
            "languages": profile.language_map(),
            "titles": [exp.title for exp in profile.experiences][:6],
            "strengths": profile.strengths,
        }

        matches: list[dict[str, Any]] = []
        for raw_job in jobs:
            job = NormalizedJob.model_validate(raw_job)
            scoring = score_job(profile, job, criteria, weights)

            try:
                data, _ = await self._ask(
                    {
                        "output_language": "fr",
                        "profile_digest": digest,
                        "job": trim_job(job.model_dump(mode="json"), 2500),
                        "scoring": scoring,
                    },
                    ctx,
                    MatchJustification,
                )
                justification = MatchJustification.model_validate(data)
            except Exception:  # LLM indisponible : on garde le calcul déterministe
                justification = MatchJustification(
                    rationale=fallback_rationale(job, scoring),
                    matched_skills=scoring["matched_skills"],
                    missing_skills=scoring["missing_skills"],
                    strengths=scoring["strengths"],
                    weaknesses=scoring["weaknesses"],
                    recommendation=scoring["recommendation"],
                )

            matches.append(
                {
                    "job": job.model_dump(mode="json"),
                    "score": scoring["score"],
                    "subscores": scoring["subscores"],
                    "weights_snapshot": scoring["weights_snapshot"],
                    "matched_skills": justification.matched_skills or scoring["matched_skills"],
                    "missing_skills": justification.missing_skills or scoring["missing_skills"],
                    "strengths": justification.strengths or scoring["strengths"],
                    "weaknesses": justification.weaknesses or scoring["weaknesses"],
                    "rationale": justification.rationale or fallback_rationale(job, scoring),
                    "recommendation": justification.recommendation,
                    "score_flags": justification.score_flags,
                }
            )

        matches.sort(key=lambda m: m["score"], reverse=True)
        return {"matches": matches}
