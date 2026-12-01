"""Agent 9 — QUALITY CONTROLLER.

Les contrôles bloquants sont déterministes (vérifiables, non négociables).
Le LLM ne peut qu'ajouter des remarques non bloquantes.
"""

from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.matching import taxonomy
from app.schemas.agents import GeneratedCv, NormalizedJob, QcIssue, QcReport
from app.schemas.profile import StructuredProfile


def deterministic_checks(
    profile: StructuredProfile,
    cv: GeneratedCv,
    job: NormalizedJob,
    letter_body: str,
) -> tuple[list[QcIssue], dict[str, bool]]:
    issues: list[QcIssue] = []

    if not profile.contact.email:
        issues.append(
            QcIssue(where="cv", quote="", reason="Adresse e-mail absente du profil", evidence="contact.email est vide")
        )

    if not job.source_url.startswith("http"):
        issues.append(
            QcIssue(where="cv", quote=job.source_url, reason="Lien d'offre invalide", evidence="source_url doit être une URL HTTP")
        )

    profile_companies = {taxonomy.normalize_text(exp.company) for exp in profile.experiences}
    for exp in cv.sections.experience:
        if taxonomy.normalize_text(exp.company) not in profile_companies:
            issues.append(
                QcIssue(
                    where="cv",
                    quote=f"{exp.title} — {exp.company}",
                    reason="Employeur absent du profil validé",
                    evidence="Aucune expérience correspondante dans profiles.experiences",
                )
            )

    profile_software = {taxonomy.normalize_text(s.name) for s in profile.software}
    for software in cv.sections.skills.software:
        if taxonomy.normalize_text(software) not in profile_software:
            issues.append(
                QcIssue(
                    where="cv",
                    quote=software,
                    reason="Logiciel non présent dans le profil",
                    evidence="profiles.software",
                )
            )

    profile_langs = set(profile.language_map().keys())
    for label in cv.sections.skills.languages:
        code = None
        for candidate in profile_langs:
            if taxonomy.LANGUAGE_LABELS.get(candidate, "").lower() in label.lower():
                code = candidate
                break
        if code is None:
            issues.append(
                QcIssue(
                    where="cv",
                    quote=label,
                    reason="Langue non présente dans le profil",
                    evidence="profiles.languages",
                )
            )

    if not letter_body.strip():
        issues.append(QcIssue(where="letter", quote="", reason="Lettre vide", evidence="body est vide"))

    senior_titles = ("directeur", "director", "cfo", "chief financial officer")
    if any(token in taxonomy.normalize_text(cv.title) for token in senior_titles):
        profile_titles = " ".join(taxonomy.normalize_text(exp.title) for exp in profile.experiences)
        if not any(token in profile_titles for token in senior_titles):
            issues.append(
                QcIssue(
                    where="cv",
                    quote=cv.title,
                    reason="Titre surclassé par rapport au parcours réel",
                    evidence="Aucun intitulé de direction dans profiles.experiences",
                )
            )

    checks = {
        "facts_verified": not issues,
        "contacts_present": bool(profile.contact.email),
        "job_link_valid": job.source_url.startswith("http"),
        "languages_verified": not any(i.reason.startswith("Langue") for i in issues),
    }
    return issues, checks


class QualityControllerAgent(BaseAgent):
    name = AgentName.QUALITY_CONTROLLER
    task = "quality_controller"
    system_prompt = prompts.QUALITY_CONTROLLER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        profile = StructuredProfile.model_validate(payload.get("profile") or {})
        cv = GeneratedCv.model_validate(payload.get("cv") or {})
        job = NormalizedJob.model_validate(payload.get("job") or {})
        letter_body = str(payload.get("letter_body") or "")

        blocking, checks = deterministic_checks(profile, cv, job, letter_body)

        data, _ = await self._ask(
            {
                "output_language": "fr",
                "blocking_issues": [b.model_dump() for b in blocking],
                "checks": checks,
                "cv_title": cv.title,
                "letter_excerpt": letter_body[:800],
            },
            ctx,
            QcReport,
        )
        report = QcReport.model_validate(data)

        # Les contrôles déterministes priment.
        report.blocking_issues = blocking
        report.checks = checks
        report.passed = not blocking
        report.verdict = "approved" if report.passed else "revise"
        return report.model_dump(mode="json")
