"""Agent 7 — ATS EVALUATOR.

Le score est calculé de façon déterministe (barème explicite) ; le LLM ne
produit que les recommandations d'amélioration. Boucle plafonnée à 3 cycles
par le workflow.
"""

from __future__ import annotations

import re
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.core.config import settings
from app.db.models import AgentName
from app.documents.cv_text import cv_to_text
from app.matching import taxonomy
from app.schemas.agents import AtsReport, GeneratedCv, NormalizedJob


def critical_keywords(job: NormalizedJob) -> list[str]:
    keywords: list[str] = []
    keywords.extend(job.skills)
    keywords.extend(job.software)
    for token in re.findall(r"[a-zA-ZÀ-ÿ]{4,}", job.title):
        keywords.append(token.lower())
    seen: set[str] = set()
    ordered: list[str] = []
    for kw in keywords:
        key = taxonomy.normalize_text(kw)
        if key and key not in seen:
            seen.add(key)
            ordered.append(kw)
    return ordered[:30]


def evaluate_deterministic(cv: GeneratedCv, job: NormalizedJob) -> tuple[int, dict[str, int], list[str], list[str]]:
    cv_text = taxonomy.normalize_text(cv_to_text(cv))
    keywords = critical_keywords(job)
    present = [kw for kw in keywords if taxonomy.normalize_text(kw) in cv_text]
    missing = [kw for kw in keywords if kw not in present]

    keyword_score = round(30 * len(present) / len(keywords)) if keywords else 30

    has_exp = bool(cv.sections.experience)
    has_edu = bool(cv.sections.education)
    has_skills = bool(cv.sections.skills.technical or cv.sections.skills.software)
    structure = 20 if has_exp and has_edu and has_skills else (14 if has_exp and has_skills else 8)

    bullets = [b for exp in cv.sections.experience for b in exp.bullets]
    avg_len = sum(len(b) for b in bullets) / len(bullets) if bullets else 0
    readability = 15 if bullets and avg_len <= 220 and len(cv.summary) <= 700 else (10 if bullets else 6)

    headings = 10 if has_exp and has_skills else 5

    title_norm = taxonomy.normalize_text(cv.title)
    title_tokens = [t for t in re.findall(r"[a-zA-ZÀ-ÿ]{4,}", taxonomy.normalize_text(job.title))]
    title_alignment = 10 if any(t in title_norm for t in title_tokens) else 4

    fmt = 10
    penalties = 0
    for banned in ("photo", "date de naissance", "fecha de nacimiento", "estado civil"):
        if banned in cv_text:
            penalties -= 5

    breakdown = {
        "keywords": keyword_score,
        "structure": structure,
        "readability": readability,
        "headings": headings,
        "title_alignment": title_alignment,
        "format": fmt,
        "penalties": penalties,
    }
    total = max(0, min(100, sum(breakdown.values())))
    return total, breakdown, missing, present


class AtsEvaluatorAgent(BaseAgent):
    name = AgentName.ATS_EVALUATOR
    task = "ats_evaluator"
    system_prompt = prompts.ATS_EVALUATOR

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        cv = GeneratedCv.model_validate(payload.get("cv") or {})
        job = NormalizedJob.model_validate(payload.get("job") or {})
        cycle = int(payload.get("cycle") or 1)
        target = int(payload.get("target") or settings.ats_target_score)

        score, breakdown, missing, present = evaluate_deterministic(cv, job)

        data, _ = await self._ask(
            {
                "output_language": "fr",
                "score": score,
                "breakdown": breakdown,
                "missing_keywords": missing,
                "present_keywords": present,
                "target": target,
                "cv_text": cv_to_text(cv),
                "job_title": job.title,
            },
            ctx,
            AtsReport,
        )
        report = AtsReport.model_validate(data)

        # Le score et le barème sont déterministes : le LLM ne les écrase pas.
        report.score = score
        report.breakdown = breakdown
        report.missing_keywords = missing
        report.needs_revision = score < target and cycle < settings.max_ats_cycles
        return report.model_dump(mode="json")
