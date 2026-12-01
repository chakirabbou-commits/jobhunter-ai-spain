"""Agent 4 — JOB HUNTER (filtrage et normalisation, sans LLM).

Reçoit des offres déjà collectées par les adaptateurs autorisés et applique
les critères dynamiques + la déduplication.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.matching.dedupe import split_duplicates, strip_legal_suffix
from app.matching import taxonomy
from app.schemas.agents import NormalizedJob
from app.schemas.criteria import SearchCriteria

FINANCE_KEYWORDS = (
    "accountant", "accounting", "accounts", "comptable", "comptabilite", "finance",
    "financial", "fp&a", "audit", "auditor", "tax", "fiscal", "treasury",
    "tresorerie", "controller", "controlling", "consolidation", "payable",
    "receivable", "bookkeep", "payroll", "paie", "billing", "credit", "reporting",
    "ifrs", "gaap", "general ledger", "invoice", "facturation",
)
FINANCE_SECTORS = {"accounting", "finance", "audit", "tax", "controlling", "comptabilite"}
EXCLUDED_TITLE_TERMS = (
    "account executive", "account manager", "sales", "engineer", "developer",
    "designer", "copywriter", "recruiter", "marketing", "customer support",
    "customer service", "compensation", "data scientist", "product manager",
    "project manager", "office manager", "executive assistant",
)


def _finance_scope(criteria: SearchCriteria) -> bool:
    sectors = {taxonomy.normalize_text(sector) for sector in criteria.sectors}
    return bool(sectors & FINANCE_SECTORS)


def _is_relevant(job: NormalizedJob) -> bool:
    title = taxonomy.normalize_text(job.title)
    skills = taxonomy.normalize_text(" ".join(job.skills or []))
    if any(term in title for term in EXCLUDED_TITLE_TERMS):
        return False
    return any(keyword in title or keyword in skills for keyword in FINANCE_KEYWORDS)


class JobHunterAgent(BaseAgent):
    name = AgentName.JOB_HUNTER
    task = "job_hunter"
    system_prompt = prompts.JOB_HUNTER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        criteria = SearchCriteria.model_validate(payload.get("criteria") or {})
        raw_jobs = [NormalizedJob.model_validate(j) for j in payload.get("raw_jobs", [])]

        accepted: list[NormalizedJob] = []
        rejected: list[dict[str, Any]] = []
        cutoff = date.today() - timedelta(days=criteria.published_within_days)
        excluded = {strip_legal_suffix(c) for c in criteria.exclude_companies}
        allowed_cities = {c.lower() for c in criteria.cities}

        for job in raw_jobs:
            reason = self._reject_reason(job, criteria, cutoff, excluded, allowed_cities)
            if reason:
                rejected.append({"source_url": job.source_url, "title": job.title, "reason": reason})
            else:
                accepted.append(job)

        unique, duplicates = split_duplicates(accepted)
        rejected.extend(duplicates)

        return {
            "jobs": [job.model_dump(mode="json") for job in unique],
            "rejected": rejected,
            "accepted_count": len(unique),
            "rejected_count": len(rejected),
        }

    @staticmethod
    def _reject_reason(
        job: NormalizedJob,
        criteria: SearchCriteria,
        cutoff: date,
        excluded: set[str],
        allowed_cities: set[str],
    ) -> str | None:
        remote_job = job.remote_type == "remote" or (
            job.city and "remote" in taxonomy.normalize_text(job.city)
        )
        if (
            job.country
            and not remote_job
            and job.country.upper() not in [c.upper() for c in criteria.countries]
        ):
            return f"pays hors périmètre ({job.country})"
        if _finance_scope(criteria) and not _is_relevant(job):
            return "hors périmètre métier (finance/comptabilité)"
        if job.city and allowed_cities:
            city_norm = taxonomy.normalize_text(job.city)
            normalized_allowed = {taxonomy.normalize_text(c) for c in allowed_cities}
            remoteish = (
                job.remote_type == "remote"
                or "remote" in city_norm
                or "anywhere" in city_norm
                or "teletravail" in city_norm
            )
            if not remoteish and not any(
                target and target in city_norm for target in normalized_allowed
            ):
                return f"ville hors périmètre ({job.city})"
        if job.published_at and job.published_at < cutoff:
            return f"offre trop ancienne ({job.published_at})"
        if strip_legal_suffix(job.company_name) in excluded:
            return "entreprise exclue par les critères"
        if criteria.french_requirement == "required" and not job.french_required:
            return "français obligatoire non mentionné"
        if job.remote_type and job.remote_type not in criteria.remote_types:
            return f"modalité non souhaitée ({job.remote_type})"
        if (
            criteria.salary_min
            and job.salary_max
            and job.salary_max < criteria.salary_min
        ):
            return "salaire sous le minimum demandé"
        if (
            criteria.salary_max
            and job.salary_min
            and job.salary_min > criteria.salary_max
        ):
            return "salaire au-dessus du maximum demandé"
        if job.experience_years_min and job.experience_years_min > criteria.experience_max_years:
            return "expérience requise au-delà du maximum"
        return None
