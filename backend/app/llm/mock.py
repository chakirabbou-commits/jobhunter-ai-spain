"""Fournisseur LLM « mock » : heuristiques déterministes.

Objectif : permettre d'exécuter **tout** le pipeline sans clé API, sans réseau
et sans coût. Ce n'est pas un faux : chaque sortie est dérivée de faits
présents dans l'entrée, par des règles explicites.

Utilisé par défaut (`LLM_MODE=mock`) et dans les tests.
"""

from __future__ import annotations

import re
from typing import Any, TypeVar

from pydantic import BaseModel

from app.documents.parse import extract_heuristics
from app.matching import taxonomy
from app.matching.scoring import fallback_rationale
from app.llm.provider import LLMProvider, LLMResult
from app.schemas.agents import (
    AtsIssue,
    AtsReport,
    CompanyCandidate,
    CompanyHunterOutput,
    CoverLetterOutput,
    CvEducationSection,
    CvExperienceSection,
    CvSections,
    CvSkillSections,
    EvidenceItem,
    GeneratedCv,
    MatchJustification,
    QcIssue,
    QcReport,
)

T = TypeVar("T", bound=BaseModel)

ACCOUNTING_SKILLS = {
    "general ledger", "accounts payable", "accounts receivable", "bank reconciliation",
    "month end close", "annual accounts", "invoicing", "fixed assets", "intercompany", "inventory",
}
FINANCE_SKILLS = {
    "budgeting", "forecasting", "variance analysis", "cost control", "cash management",
    "cash flow", "financial statements", "kpi reporting", "transfer pricing", "credit control",
}
AUDIT_TAX_SKILLS = {
    "internal audit", "external audit", "vat", "corporate tax", "sox", "ifrs",
    "spanish gaap", "french gaap", "consolidation",
}
REPORTING_SKILLS = {"financial reporting", "management accounting", "erp", "process improvement"}

def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _group_skills(skills: list[str]) -> CvSkillSections:
    technical = [s for s in skills if s not in ("erp", "process improvement")]
    return CvSkillSections(technical=technical[:14])


def _mock_cv_analyst(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("cv_text", ""))
    heuristics = extract_heuristics(text)
    skills = list(heuristics["skills"])

    experiences = list(heuristics.get("experiences") or [])
    education = list(heuristics.get("education") or [])
    years = float(heuristics["years_experience"] or 0.0)

    suggested: list[str] = []
    if {"accounts payable", "accounts receivable", "general ledger"} & set(skills):
        suggested.extend(["Financial Accountant", "Contable", "Accounts Payable Specialist"])
    if {"budgeting", "forecasting", "variance analysis", "cost control"} & set(skills):
        suggested.extend(["Financial Controller", "Contrôleur de gestion", "Controller Financiero"])
    if {"external audit", "internal audit"} & set(skills):
        suggested.append("Auditor Financiero")
    if {"corporate tax", "vat"} & set(skills):
        suggested.append("Fiscalista")
    if not suggested:
        suggested = ["Financial Accountant", "Contable", "Assistant Comptable"]

    strengths: list[str] = []
    if skills:
        strengths.append("Compétences métier identifiées : " + ", ".join(skills[:5]))
    if any(l["language"] == "fr" for l in heuristics["languages"]):
        strengths.append("Profil francophone")
    if heuristics["software"]:
        strengths.append("Logiciels : " + ", ".join(s["name"] for s in heuristics["software"][:5]))

    gaps: list[str] = []
    if not any(l["language"] == "es" for l in heuristics["languages"]):
        gaps.append("Niveau d'espagnol non explicite dans le CV")
    if not heuristics["software"]:
        gaps.append("Aucun logiciel financier explicitement mentionné")
    if not experiences:
        gaps.append("Expériences non détectées automatiquement : à compléter manuellement")

    headline = experiences[0]["title"] if experiences else "Profil finance / comptabilité"
    summary_bits = []
    if years:
        summary_bits.append(f"{years:g} ans d'expérience")
    if skills:
        summary_bits.append("compétences en " + ", ".join(skills[:4]))
    if heuristics["languages"]:
        summary_bits.append("langues : " + ", ".join(l["language"] for l in heuristics["languages"]))

    return {
        "full_name": heuristics["full_name"],
        "headline": headline,
        "summary": (", ".join(summary_bits) + ".") if summary_bits else "",
        "years_experience_total": years,
        "experiences": experiences,
        "education": education,
        "skills": {
            "accounting": [s for s in skills if s in ACCOUNTING_SKILLS],
            "finance": [s for s in skills if s in FINANCE_SKILLS],
            "audit_tax": [s for s in skills if s in AUDIT_TAX_SKILLS],
            "reporting": [s for s in skills if s in REPORTING_SKILLS],
            "other": [s for s in skills if s not in ACCOUNTING_SKILLS | FINANCE_SKILLS | AUDIT_TAX_SKILLS | REPORTING_SKILLS],
        },
        "software": heuristics["software"],
        "languages": heuristics["languages"],
        "certifications": [],
        "strengths": strengths,
        "gaps": gaps,
        "suggested_titles": list(dict.fromkeys(suggested))[:5],
        "contact": {**heuristics["contact"], "city": None, "country": None},
        "warnings": [] if text.strip() else ["CV vide ou illisible"],
    }


def _french_sentence(text: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if re.search(r"fran[cç]|french", taxonomy.normalize_text(sentence)):
            cleaned = sentence.strip()
            if cleaned:
                return cleaned[:300]
    return None


def _mock_company_hunter(payload: dict[str, Any]) -> dict[str, Any]:
    samples: list[dict[str, Any]] = payload.get("job_samples") or []
    grouped: dict[str, dict[str, Any]] = {}

    for sample in samples:
        name = str(sample.get("company_name") or "").strip()
        if not name:
            continue
        entry = grouped.setdefault(name, {"samples": [], "city": sample.get("city")})
        entry["samples"].append(sample)

    companies: list[CompanyCandidate] = []
    for name, entry in grouped.items():
        evidence: list[EvidenceItem] = []
        required = False
        desired = False
        for sample in entry["samples"]:
            description = str(sample.get("description") or "")
            req, des = taxonomy.french_requirement_level(description)
            required = required or req
            desired = desired or des
            quote = _french_sentence(description)
            if quote:
                evidence.append(
                    EvidenceItem(
                        claim_type="job_offer",
                        quote=quote,
                        source_url=sample.get("source_url"),
                    )
                )
        name_signal = bool(re.search(r"franc|french", taxonomy.normalize_text(name)))
        confidence = 0
        if required:
            confidence = 85
        elif desired:
            confidence = 70
        elif name_signal:
            confidence = 55
        else:
            confidence = 30

        status = "verified" if confidence >= 70 and evidence else ("inferred" if confidence >= 50 else "unverified")
        companies.append(
            CompanyCandidate(
                name=name,
                city=entry.get("city"),
                website=None,
                careers_url=None,
                french_market_link=evidence[0].quote if evidence else None,
                french_speaking_evidence=evidence[0].quote if evidence else None,
                confidence=confidence,
                status=status,
                evidence=evidence[:3],
            )
        )

    return CompanyHunterOutput(companies=companies, warnings=[]).model_dump(mode="json")


def _mock_job_matcher(payload: dict[str, Any]) -> dict[str, Any]:
    job = payload.get("job", {})
    scoring = payload.get("scoring", {})
    return MatchJustification(
        score_flags=[],
        rationale=fallback_rationale(job, scoring),
        matched_skills=scoring.get("matched_skills", []),
        missing_skills=scoring.get("missing_skills", []),
        strengths=scoring.get("strengths", []),
        weaknesses=scoring.get("weaknesses", []),
        recommendation=scoring.get("recommendation", "consider"),
    ).model_dump(mode="json")


def _ordered_skills(profile: dict[str, Any], job: dict[str, Any]) -> list[str]:
    job_keywords = set(taxonomy.extract_skills(str(job.get("description") or "") + " " + str(job.get("title") or "")))
    skills_obj = profile.get("skills") or {}
    all_skills: list[str] = []
    for group in ("accounting", "finance", "audit_tax", "reporting", "other"):
        all_skills.extend(skills_obj.get(group, []) or [])
    priority = [s for s in all_skills if s in job_keywords]
    rest = [s for s in all_skills if s not in job_keywords]
    return priority + rest


def _mock_cv_optimizer(payload: dict[str, Any]) -> dict[str, Any]:
    profile = payload.get("profile") or {}
    job = payload.get("job") or {}
    language = payload.get("language") or "fr"

    job_title = str(job.get("title") or profile.get("headline") or "Profil finance")
    years = float(profile.get("years_experience_total") or 0)
    skills = _ordered_skills(profile, job)
    software = [s.get("name") for s in profile.get("software", []) if s.get("name")]
    languages = [
        f"{taxonomy.LANGUAGE_LABELS.get(str(l.get('language')).lower(), l.get('language'))} — {l.get('level')}"
        for l in profile.get("languages", [])
    ]

    summary = profile.get("summary") or ""
    if not summary:
        bits = []
        if years:
            bits.append(f"{years:g} ans d'expérience")
        if skills:
            bits.append("en " + ", ".join(skills[:4]))
        summary = ", ".join(bits).capitalize() + "." if bits else ""

    experiences: list[CvExperienceSection] = []
    for exp in profile.get("experiences", [])[:6]:
        bullets = list(exp.get("achievements") or []) + list(exp.get("missions") or [])
        experiences.append(
            CvExperienceSection(
                company=exp.get("company", ""),
                title=exp.get("title", ""),
                city=exp.get("city"),
                country=exp.get("country"),
                period=f"{exp.get('start') or '—'} – {exp.get('end') or ('présent' if exp.get('is_current') else '—')}",
                bullets=[b for b in bullets if b][:5],
            )
        )

    education = [
        CvEducationSection(
            degree=e.get("degree", ""),
            institution=e.get("institution", ""),
            year=str(e.get("year")) if e.get("year") else None,
        )
        for e in profile.get("education", [])
    ]

    keywords_integrated = [s for s in skills if s in taxonomy.extract_skills(str(job.get("description") or ""))]

    return GeneratedCv(
        language=language,
        title=job_title,
        summary=summary,
        sections=CvSections(
            experience=experiences,
            education=education,
            skills=CvSkillSections(
                technical=skills[:12],
                software=software[:10],
                languages=languages,
            ),
            certifications=profile.get("certifications", []) or [],
        ),
        keywords_integrated=keywords_integrated,
        changes=[
            {"what": "Titre aligné sur l'intitulé de l'offre", "why": "améliore la correspondance ATS"},
            {"what": "Compétences réordonnées", "why": "priorité aux mots-clés de l'annonce"},
        ],
        facts_used=[f"Profil structuré : {len(experiences)} expériences, {len(skills)} compétences"],
        warnings=[],
    ).model_dump(mode="json")


def _mock_ats_evaluator(payload: dict[str, Any]) -> dict[str, Any]:
    missing = payload.get("missing_keywords") or []
    score = int(payload.get("score") or 0)
    target = int(payload.get("target") or 80)
    issues = [
        AtsIssue(
            severity="high" if i < 3 else "medium",
            issue=f"Mot-clé absent : {keyword}",
            fix=f"Intégrer « {keyword} » dans une réalisation réelle si c'est véridique.",
        )
        for i, keyword in enumerate(missing[:6])
    ]
    if score < 50:
        issues.append(
            AtsIssue(severity="high", issue="Structure insuffisamment standard", fix="Utiliser des titres de rubriques standards.")
        )
    return AtsReport(
        score=score,
        missing_keywords=missing,
        issues=issues,
        needs_revision=score < target,
    ).model_dump(mode="json")


def _mock_cover_letter(payload: dict[str, Any]) -> dict[str, Any]:
    profile = payload.get("profile") or {}
    job = payload.get("job") or {}
    company_raw = payload.get("company") or job.get("company_name") or "la empresa"
    if isinstance(company_raw, dict):
        company = str(company_raw.get("name") or company_raw.get("company") or "la empresa")
    else:
        company = str(company_raw)
    language = payload.get("language") or "es"
    title = job.get("title") or "el puesto"
    years = float(profile.get("years_experience_total") or 0)
    skills = _ordered_skills(profile, job)[:3]
    languages = [l.get("language") for l in profile.get("languages", [])]
    facts: list[str] = []

    if language == "es":
        opening = f"Me dirijo a ustedes para presentar mi candidatura al puesto de {title} en {company}."
        if years:
            facts.append(f"{years:g} años de experiencia")
            opening += f" Cuento con {years:g} años de experiencia en el ámbito financiero y contable."
        if skills:
            facts.append("competencias: " + ", ".join(skills))
            opening += " Mi experiencia incluye " + ", ".join(skills) + "."
        if "fr" in languages:
            facts.append("perfil francófono")
            opening += " Además, mi dominio del francés me permite colaborar directamente con clientes y equipos francófonos."
        closing = (
            "Quedo a su disposición para ampliar esta información en una entrevista. "
            "Atentamente,"
        )
        subject = f"Candidatura — {title}"
        body = f"{opening}\n\n{closing}"
    elif language == "fr":
        opening = f"Madame, Monsieur,\n\nJe vous adresse ma candidature au poste de {title} au sein de {company}."
        if years:
            facts.append(f"{years:g} ans d'expérience")
            opening += f" Je dispose de {years:g} ans d'expérience en finance et comptabilité."
        if skills:
            facts.append("compétences : " + ", ".join(skills))
            opening += " Mon parcours couvre notamment " + ", ".join(skills) + "."
        if "fr" in languages:
            facts.append("profil francophone")
        closing = "Je reste à votre disposition pour un entretien. Cordialement,"
        subject = f"Candidature — {title}"
        body = f"{opening}\n\n{closing}"
    else:
        opening = f"Dear Hiring Team,\n\nI am applying for the {title} position at {company}."
        if years:
            facts.append(f"{years:g} years of experience")
            opening += f" I have {years:g} years of experience in finance and accounting."
        if skills:
            facts.append("skills: " + ", ".join(skills))
            opening += " My background includes " + ", ".join(skills) + "."
        closing = "I would welcome the opportunity to discuss this further. Kind regards,"
        subject = f"Application — {title}"
        body = f"{opening}\n\n{closing}"

    return CoverLetterOutput(
        language=language,
        subject_line=subject,
        body=body,
        facts_used=facts,
        tone="professionnel",
        word_count=len(body.split()),
        warnings=[] if facts else ["Aucun fait exploitable dans le profil"],
    ).model_dump(mode="json")


def _mock_quality_controller(payload: dict[str, Any]) -> dict[str, Any]:
    blocking = [QcIssue(**issue) for issue in payload.get("blocking_issues", [])]
    return QcReport(
        passed=not blocking,
        blocking_issues=blocking,
        non_blocking_issues=payload.get("non_blocking_issues", []),
        checks=payload.get("checks", {}),
        verdict="approved" if not blocking else "revise",
    ).model_dump(mode="json")


class MockProvider(LLMProvider):
    name = "mock"
    model = "mock-deterministic"

    _HANDLERS = {
        "cv_analyst": _mock_cv_analyst,
        "company_hunter": _mock_company_hunter,
        "job_matcher": _mock_job_matcher,
        "cv_optimizer": _mock_cv_optimizer,
        "ats_evaluator": _mock_ats_evaluator,
        "cover_letter": _mock_cover_letter,
        "quality_controller": _mock_quality_controller,
    }

    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        payload: dict[str, Any],
        output_model: type[T],
    ) -> LLMResult:
        handler = self._HANDLERS.get(task)
        if handler is None:
            data = output_model().model_dump(mode="json")
        else:
            raw = handler(payload)
            data = output_model.model_validate(raw).model_dump(mode="json")

        tokens_in = _estimate_tokens(system) + _estimate_tokens(str(payload))
        tokens_out = _estimate_tokens(str(data))
        return LLMResult(
            data=data,
            provider=self.name,
            model=self.model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=0.0,
        )

    async def complete_text(self, *, task: str, system: str, payload: dict[str, Any]) -> LLMResult:
        return LLMResult(
            data={"text": ""},
            provider=self.name,
            model=self.model,
            tokens_in=_estimate_tokens(system),
            tokens_out=1,
            cost_usd=0.0,
        )
