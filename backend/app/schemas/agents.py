"""Schémas Pydantic — entrées/sorties des agents (contrats inter-agents)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# --------------------------------------------------------------------------- #
# Agent 3 — Company Hunter
# --------------------------------------------------------------------------- #
class EvidenceItem(BaseModel):
    claim_type: Literal[
        "job_offer", "client_reference", "subsidiary", "language_requirement", "other"
    ] = "other"
    quote: str
    source_url: str | None = None


class CompanyCandidate(BaseModel):
    name: str
    city: str | None = None
    country: str = "ES"
    website: str | None = None
    careers_url: str | None = None
    sector: str | None = None
    size_estimate: str | None = None
    french_market_link: str | None = None
    french_speaking_evidence: str | None = None
    confidence: int = Field(0, ge=0, le=100)
    status: Literal["verified", "inferred", "unverified"] = "unverified"
    evidence: list[EvidenceItem] = Field(default_factory=list)


class CompanyHunterOutput(BaseModel):
    companies: list[CompanyCandidate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Agent 4 — Job Hunter
# --------------------------------------------------------------------------- #
class JobLanguage(BaseModel):
    language: str
    level: str | None = None
    required: bool = False


class NormalizedJob(BaseModel):
    external_id: str | None = None
    source: str
    source_url: str
    title: str
    company_name: str
    city: str | None = None
    province: str | None = None
    country: str = "ES"
    published_at: date | None = None
    description: str
    skills: list[str] = Field(default_factory=list)
    software: list[str] = Field(default_factory=list)
    languages: list[JobLanguage] = Field(default_factory=list)
    experience_years_min: float | None = None
    seniority: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str = "EUR"
    contract_type: str | None = None
    remote_type: Literal["onsite", "hybrid", "remote"] | None = None
    sector: str | None = None
    french_required: bool = False
    french_desired: bool = False
    language_of_posting: str | None = None


class JobHunterOutput(BaseModel):
    jobs: list[NormalizedJob] = Field(default_factory=list)
    rejected: list[dict] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Agent 5 — Job Matcher
# --------------------------------------------------------------------------- #
class MatchJustification(BaseModel):
    score_flags: list[str] = Field(default_factory=list)
    rationale: str = ""
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    recommendation: Literal["strong_apply", "apply", "consider", "skip"] = "consider"

    @field_validator(
        "score_flags", "matched_skills", "missing_skills", "strengths", "weaknesses",
        mode="before",
    )
    @classmethod
    def _coerce_string_list(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            return [str(value)]
        items: list[str] = []
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if isinstance(item, str):
                items.append(item)
            elif isinstance(item, dict):
                for key in ("skill", "flag", "reason", "value", "description", "text", "label", "field"):
                    if item.get(key):
                        items.append(str(item[key]))
                        break
                else:
                    items.append(str(item))
            else:
                items.append(str(item))
        return items

    @field_validator("rationale", mode="before")
    @classmethod
    def _coerce_rationale(cls, value: object) -> str:
        if isinstance(value, dict):
            return " ".join(str(part) for part in value.values() if part)
        return str(value or "")

    @field_validator("recommendation", mode="before")
    @classmethod
    def _normalize_recommendation(cls, value: object) -> str:
        text = str(value or "").strip().lower()
        if text in ("strong_apply", "apply", "consider", "skip"):
            return text
        if any(word in text for word in ("strong", "fortement", "prioritaire", "excellent")):
            return "strong_apply"
        if any(word in text for word in ("skip", "ne pas postuler", "éviter", "eviter", "rejet", "no apply")):
            return "skip"
        if any(word in text for word in ("consider", "envisager", "peut-être", "peut etre", "moyen")):
            return "consider"
        return "apply"


# --------------------------------------------------------------------------- #
# Agent 6 — CV Optimizer
# --------------------------------------------------------------------------- #
class CvExperienceSection(BaseModel):
    company: str
    title: str
    city: str | None = None
    country: str | None = None
    period: str
    bullets: list[str] = Field(default_factory=list)


class CvEducationSection(BaseModel):
    degree: str
    institution: str
    year: str | None = None


class CvSkillSections(BaseModel):
    technical: list[str] = Field(default_factory=list)
    software: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class CvSections(BaseModel):
    experience: list[CvExperienceSection] = Field(default_factory=list)
    education: list[CvEducationSection] = Field(default_factory=list)
    skills: CvSkillSections = Field(default_factory=CvSkillSections)
    certifications: list[str] = Field(default_factory=list)


class GeneratedCv(BaseModel):
    language: Literal["fr", "es", "en"] = "fr"
    title: str = ""
    summary: str = ""
    sections: CvSections = Field(default_factory=CvSections)
    keywords_integrated: list[str] = Field(default_factory=list)
    changes: list[dict] = Field(default_factory=list)
    facts_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @field_validator("keywords_integrated", "facts_used", "warnings", mode="before")
    @classmethod
    def _coerce_lists(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        items: list[str] = []
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if isinstance(item, str):
                items.append(item)
            elif isinstance(item, dict):
                items.append(
                    str(
                        item.get("code")
                        or item.get("statement")
                        or item.get("message")
                        or item.get("value")
                        or item
                    )
                )
            else:
                items.append(str(item))
        return items


# --------------------------------------------------------------------------- #
# Agent 7 — ATS Evaluator
# --------------------------------------------------------------------------- #
class AtsIssue(BaseModel):
    severity: Literal["high", "medium", "low"] = "medium"
    issue: str = ""
    fix: str = ""

    @field_validator("severity", mode="before")
    @classmethod
    def _normalize_severity(cls, value: object) -> str:
        text = str(value or "medium").strip().lower()
        if text in ("high", "haute", "élevée", "elevee", "critique"):
            return "high"
        if text in ("low", "basse", "faible"):
            return "low"
        return "medium"

    @field_validator("issue", mode="before")
    @classmethod
    def _normalize_issue(cls, value: object) -> str:
        if isinstance(value, dict):
            return str(value.get("message") or value.get("description") or value.get("issue") or value)
        return str(value or "")

    @field_validator("fix", mode="before")
    @classmethod
    def _normalize_fix(cls, value: object) -> str:
        if isinstance(value, dict):
            return str(value.get("recommendation") or value.get("fix") or value.get("action") or value)
        return str(value or "")


class AtsReport(BaseModel):
    score: int = Field(0, ge=0, le=100)
    breakdown: dict[str, int] = Field(default_factory=dict)
    missing_keywords: list[str] = Field(default_factory=list)
    issues: list[AtsIssue] = Field(default_factory=list)
    needs_revision: bool = False
    disclaimer: str = "Estimation interne, non représentative d'un ATS propriétaire."

    @field_validator("breakdown", mode="before")
    @classmethod
    def _coerce_breakdown(cls, value: object) -> dict[str, int]:
        if not isinstance(value, dict):
            return {}
        normalized: dict[str, int] = {}
        for key, item in value.items():
            if isinstance(item, dict):
                item = item.get("points", item.get("obtained", item.get("score", 0)))
            try:
                normalized[str(key)] = int(item)
            except (TypeError, ValueError):
                normalized[str(key)] = 0
        return normalized

    @field_validator("missing_keywords", mode="before")
    @classmethod
    def _coerce_keywords(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        items: list[str] = []
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if isinstance(item, str):
                items.append(item)
            elif isinstance(item, dict):
                items.append(str(item.get("keyword") or item.get("skill") or item.get("value") or item))
            else:
                items.append(str(item))
        return items

    @field_validator("issues", mode="before")
    @classmethod
    def _coerce_issues(cls, value: object) -> list[dict]:
        if not value:
            return []
        items = value if isinstance(value, (list, tuple)) else [value]
        normalized: list[dict] = []
        for item in items:
            if isinstance(item, str):
                normalized.append({"issue": item, "fix": ""})
            elif isinstance(item, dict):
                normalized.append({**item, "issue": str(item.get("issue") or ""), "fix": str(item.get("fix") or "")})
        return normalized


# --------------------------------------------------------------------------- #
# Agent 8 — Cover Letter
# --------------------------------------------------------------------------- #
class CoverLetterOutput(BaseModel):
    language: Literal["fr", "es", "en"] = "es"
    subject_line: str = ""
    body: str = ""
    facts_used: list[str] = Field(default_factory=list)
    tone: str = "professionnel"
    word_count: int = 0
    warnings: list[str] = Field(default_factory=list)

    @field_validator("body", mode="before")
    @classmethod
    def _coerce_body(cls, value: object) -> str:
        if isinstance(value, dict):
            return "\n\n".join(str(part) for part in value.values() if part)
        return str(value or "")

    @field_validator("facts_used", mode="before")
    @classmethod
    def _coerce_facts(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        items: list[str] = []
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if isinstance(item, str):
                items.append(item)
            elif isinstance(item, dict):
                items.append(str(item.get("claim") or item.get("fact") or item.get("value") or item))
            else:
                items.append(str(item))
        return items


# --------------------------------------------------------------------------- #
# Agent 9 — Quality Controller
# --------------------------------------------------------------------------- #
class QcIssue(BaseModel):
    where: Literal["cv", "letter"] = "cv"
    quote: str = ""
    reason: str = ""
    evidence: str = ""


class QcReport(BaseModel):
    passed: bool = True
    blocking_issues: list[QcIssue] = Field(default_factory=list)
    non_blocking_issues: list[dict] = Field(default_factory=list)
    checks: dict[str, bool] = Field(default_factory=dict)
    verdict: Literal["approved", "revise", "rejected"] = "approved"

    @field_validator("checks", mode="before")
    @classmethod
    def _coerce_checks(cls, value: object) -> dict[str, bool]:
        if not isinstance(value, dict):
            return {}
        return {str(key): bool(item) if item is not None else False for key, item in value.items()}


# --------------------------------------------------------------------------- #
# Agent 10 — Application Manager
# --------------------------------------------------------------------------- #
class FollowUpDraft(BaseModel):
    application_id: str
    company: str
    job_title: str
    days_since: int
    draft_subject: str
    draft_body: str


class ApplicationStats(BaseModel):
    total: int = 0
    sent: int = 0
    responded: int = 0
    response_rate: float = 0.0
    avg_response_days: float | None = None
    by_sector: list[dict] = Field(default_factory=list)
    by_city: list[dict] = Field(default_factory=list)


class ApplicationManagerOutput(BaseModel):
    follow_ups_due: list[FollowUpDraft] = Field(default_factory=list)
    stats: ApplicationStats = Field(default_factory=ApplicationStats)
    alerts: list[str] = Field(default_factory=list)
