"""Agent 6 — CV OPTIMIZER.

Réécrit la forme, jamais les faits. `sanitize_cv` est un garde-fou
déterministe qui supprime toute donnée inventée par le LLM.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent, trim_job
from app.agents import prompts
from app.db.models import AgentName
from app.matching import taxonomy
from app.schemas.agents import (
    CvEducationSection,
    CvExperienceSection,
    GeneratedCv,
)
from app.schemas.profile import StructuredProfile


def enrich_locations(cv: GeneratedCv, profile: StructuredProfile) -> GeneratedCv:
    """Complète ville/pays des expériences depuis le profil validé (faits réels)."""
    for section in cv.sections.experience:
        if section.city and section.country:
            continue
        best = None
        best_score = 0
        company = taxonomy.normalize_text(section.company)
        title = taxonomy.normalize_text(section.title)
        for experience in profile.experiences:
            score = 0
            exp_company = taxonomy.normalize_text(experience.company)
            exp_title = taxonomy.normalize_text(experience.title)
            if company and (company in exp_company or exp_company in company):
                score += 2
            if title and (title in exp_title or exp_title in title):
                score += 2
            if score > best_score:
                best, best_score = experience, score
        if best is not None and best_score >= 2:
            section.city = section.city or best.city
            section.country = section.country or best.country
    return cv


def ensure_completeness(cv: GeneratedCv, profile: StructuredProfile) -> GeneratedCv:
    """Si le LLM omet des rubriques, on les reconstruit depuis le profil validé."""
    if not cv.sections.experience:
        for experience in profile.experiences[:8]:
            bullets = list(experience.missions or []) + list(experience.achievements or [])
            period = " - ".join(
                part
                for part in (
                    experience.start or "",
                    "présent" if experience.is_current else (experience.end or ""),
                )
                if part
            )
            cv.sections.experience.append(
                CvExperienceSection(
                    company=experience.company,
                    title=experience.title,
                    city=experience.city,
                    country=experience.country,
                    period=period or "—",
                    bullets=bullets[:5],
                )
            )
    if not cv.sections.education:
        for education in profile.education[:6]:
            cv.sections.education.append(
                CvEducationSection(
                    degree=education.degree,
                    institution=education.institution,
                    year=str(education.year) if education.year else None,
                )
            )
    if not cv.sections.skills.technical:
        cv.sections.skills.technical = profile.skills.all_skills()[:14]
    if not cv.sections.skills.software:
        cv.sections.skills.software = [item.name for item in profile.software][:10]
    cv.sections.skills.languages = [
        f"{taxonomy.LANGUAGE_LABELS.get(code, code)} — {level}"
        for code, level in profile.language_map().items()
    ]
    return cv


def sanitize_cv(cv: GeneratedCv, profile: StructuredProfile) -> GeneratedCv:
    """Force la cohérence factuelle du CV généré avec le profil validé."""
    profile_companies = {taxonomy.normalize_text(exp.company) for exp in profile.experiences}
    allowed_software = {taxonomy.normalize_text(s.name) for s in profile.software}
    profile_langs = profile.language_map()

    kept_experiences = []
    for exp in cv.sections.experience:
        key = taxonomy.normalize_text(exp.company)
        if any(key and (key in company or company in key) for company in profile_companies if company):
            kept_experiences.append(exp)
    cv.sections.experience = kept_experiences

    cv.sections.skills.software = [
        s for s in cv.sections.skills.software if taxonomy.normalize_text(s) in allowed_software
    ]

    labels = []
    for code, level in profile_langs.items():
        labels.append(f"{taxonomy.LANGUAGE_LABELS.get(code, code)} — {level}")
    cv.sections.skills.languages = labels

    profile_skill_names = {
        taxonomy.normalize_text(s) for s in profile.skills.all_skills()
    }
    technical = []
    for skill in cv.sections.skills.technical:
        canonical = taxonomy.canonical_skill(skill)
        if canonical or taxonomy.normalize_text(skill) in profile_skill_names:
            technical.append(skill)
    cv.sections.skills.technical = technical

    return cv


class CvOptimizerAgent(BaseAgent):
    name = AgentName.CV_OPTIMIZER
    task = "cv_optimizer"
    system_prompt = prompts.CV_OPTIMIZER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        profile = StructuredProfile.model_validate(payload.get("profile") or {})
        language = payload.get("language") or "fr"

        data, _ = await self._ask(
            {
                "output_language": language,
                "profile": profile.model_dump(mode="json"),
                "job": trim_job(payload.get("job") or {}, 2500),
                "previous_issues": payload.get("previous_issues") or [],
            },
            ctx,
            GeneratedCv,
        )

        cv = GeneratedCv.model_validate(data)
        cv.language = language  # type: ignore[assignment]
        cv = sanitize_cv(cv, profile)
        cv = enrich_locations(cv, profile)
        cv = ensure_completeness(cv, profile)
        if not cv.title:
            cv.title = str((payload.get("job") or {}).get("title") or "")
        return cv.model_dump(mode="json")
