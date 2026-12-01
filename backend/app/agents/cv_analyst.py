"""Agent 1 — CV ANALYST."""

from __future__ import annotations

import re
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.documents.parse import explicit_years_experience, extract_heuristics
from app.matching import taxonomy
from app.schemas.profile import Education, Experience, LanguageSkill, StructuredProfile


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]{3,}", taxonomy.normalize_text(value or ""))}


def _overlap(left: str, right: str) -> float:
    left_tokens = _tokens(left)
    if not left_tokens:
        return 0.0
    return len(left_tokens & _tokens(right)) / len(left_tokens)


def ground_education_years(
    profile: StructuredProfile, deterministic: list[dict[str, Any]]
) -> None:
    """Corrige les années de formation avec l'extraction déterministe du fichier.

    Le LLM peut décaler une année (il a lu une date voisine). Le texte du CV,
    lui, ne bouge pas : en cas de divergence, on garde l'année du document.
    """
    if not deterministic:
        return
    for education in profile.education:
        best: dict[str, Any] | None = None
        best_score = 0.0
        for candidate in deterministic:
            score = _overlap(education.degree, str(candidate.get("degree") or ""))
            score += 0.5 * _overlap(
                education.institution, str(candidate.get("institution") or "")
            )
            if score > best_score:
                best, best_score = candidate, score
        if best is None or best_score < 0.35:
            continue
        expected = best.get("year")
        if expected and education.year != expected:
            if education.year is not None:
                profile.warnings.append(
                    f"Année de formation corrigée ({education.degree[:40]}) : "
                    f"{education.year} → {expected}, valeur lue dans le CV."
                )
            education.year = int(expected)


class CvAnalystAgent(BaseAgent):
    name = AgentName.CV_ANALYST
    task = "cv_analyst"
    system_prompt = prompts.CV_ANALYST

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        cv_text = str(payload.get("cv_text", ""))
        heuristics = extract_heuristics(cv_text)

        data, result = await self._ask(
            {
                "output_language": "fr",
                "filename": payload.get("filename"),
                "cv_text": cv_text,
                "heuristic_hints": heuristics,
            },
            ctx,
            StructuredProfile,
        )

        profile = StructuredProfile.model_validate(data)
        if result.meta.get("fallback"):
            profile.warnings.append(
                "TokenHarbor indisponible : profil extrait par les heuristiques déterministes."
            )

        # Les années de formation sont revérifiées dans le texte source.
        ground_education_years(profile, heuristics.get("education", []))

        # Le total annoncé dans le CV prime sur un recalcul approximatif du LLM.
        explicit_years = explicit_years_experience(cv_text)
        if explicit_years is not None and abs(
            float(profile.years_experience_total or 0) - explicit_years
        ) > 1.0:
            profile.warnings.append(
                f"Années d'expérience alignées sur le CV : "
                f"{profile.years_experience_total:g} → {explicit_years:g} "
                "(total explicitement annoncé)."
            )
            profile.years_experience_total = explicit_years

        # Garde-fous post-LLM : compléter avec les faits détectés, jamais l'inverse.
        if not profile.contact.email and heuristics["contact"].get("email"):
            profile.contact.email = heuristics["contact"]["email"]
        if not profile.contact.phone and heuristics["contact"].get("phone"):
            profile.contact.phone = heuristics["contact"]["phone"]
        if not profile.contact.linkedin and heuristics["contact"].get("linkedin"):
            profile.contact.linkedin = heuristics["contact"]["linkedin"]
        if not profile.full_name and heuristics.get("full_name"):
            profile.full_name = heuristics["full_name"]
        if profile.years_experience_total <= 0 and heuristics.get("years_experience"):
            profile.years_experience_total = float(heuristics["years_experience"])

        # Une langue détectée explicitement dans le CV ne doit pas disparaître.
        known = {lang.language for lang in profile.languages}
        for hint in heuristics.get("languages", []):
            if hint["language"] not in known:
                profile.languages.append(LanguageSkill.model_validate(hint))

        # Faits déterministes extraits du texte : jamais inventés, donc utilisables
        # comme filet de sécurité si le LLM (ou le mock) n'a rien structuré.
        if not profile.experiences:
            for item in heuristics.get("experiences", []):
                try:
                    profile.experiences.append(Experience.model_validate(item))
                except Exception:  # noqa: BLE001 - une entrée isolée ne doit rien bloquer
                    continue
        if not profile.education:
            for item in heuristics.get("education", []):
                try:
                    profile.education.append(Education.model_validate(item))
                except Exception:  # noqa: BLE001
                    continue

        if not cv_text.strip():
            profile.warnings.append("Aucun texte extrait du fichier (PDF scanné ?).")

        return profile.model_dump(mode="json")
