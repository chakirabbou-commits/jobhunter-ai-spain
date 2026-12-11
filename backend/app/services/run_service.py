"""Service d'exécution des runs (recherche complète et analyse de CV).

C'est le seul module qui relie : base de données, ingestion, workflow et
persistance des résultats. Les agents restent purs (entrée → sortie).
"""

from __future__ import annotations

import logging
import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.base import AgentContext
from app.agents.cv_analyst import CvAnalystAgent
from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.core.errors import BudgetExceededError, NotFoundError
from app.core.urls import is_placeholder_url
from app.db.models import (
    AgentName,
    AgentRun,
    AgentStep,
    AtsEvaluation,
    Company,
    CompanyEvidence,
    Document,
    DocumentFormat,
    DocumentKind,
    EvidenceStatus,
    Job,
    JobMatch,
    JobStatus,
    Profile,
    ProviderSetting,
    Recommendation,
    RunStatus,
    SearchConfig,
    StepStatus,
    User,
    utcnow,
)
from app.documents.docx_render import render_cv_docx, render_letter_docx
from app.documents.pdf_render import render_cv_pdf, render_letter_pdf
from app.documents.storage import relative_to_storage, save_document
from app.graph.state import WorkflowState
from app.graph.workflow import build_workflow, initial_state, run_workflow
from app.ingestion.base import SourceQuery
from app.ingestion.registry import SourceSpec, collect
from app.llm.budget import RunBudget
from app.llm.factory import build_provider
from app.llm.provider import LLMProvider
from app.matching.dedupe import description_hash, strip_legal_suffix
from app.schemas.agents import CoverLetterOutput, GeneratedCv
from app.schemas.criteria import SearchCriteria
from app.schemas.profile import StructuredProfile
from app.services.criteria_service import get_current_criteria, get_weights
from app.services.profile_service import (
    require_active_profile,
    upsert_from_structured,
)
from app.services.serializers import document_contact, profile_to_schema

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Provider
# --------------------------------------------------------------------------- #
def resolve_provider(db: Session, user: User) -> LLMProvider:
    """Provider de l'utilisateur : réglage en base, sinon configuration d'environnement."""
    setting = db.scalar(
        select(ProviderSetting)
        .where(
            ProviderSetting.user_id == user.id,
            ProviderSetting.provider.in_(("tokenharbor", "deepseek")),
            ProviderSetting.is_active.is_(True),
        )
        .order_by(ProviderSetting.provider.desc())  # "tokenharbor" avant "deepseek"
    )
    if setting and setting.api_key_enc:
        try:
            api_key = decrypt_secret(setting.api_key_enc)
            return build_provider(
                api_key=api_key,
                base_url=setting.base_url,
                model=setting.model,
                provider=setting.provider,
            )
        except ValueError:
            logger.warning("Clé fournisseur illisible, repli sur la configuration d'environnement.")
    return build_provider(provider=settings.llm_provider)


# --------------------------------------------------------------------------- #
# Analyse de CV
# --------------------------------------------------------------------------- #
async def execute_cv_analysis(
    db: Session,
    *,
    user: User,
    cv_text: str,
    filename: str,
) -> tuple[Profile, StructuredProfile, AgentRun]:
    run = AgentRun(user_id=user.id, workflow="cv_analysis", status=RunStatus.RUNNING)
    db.add(run)
    db.commit()
    db.refresh(run)

    budget = RunBudget()
    ctx = AgentContext(provider=resolve_provider(db, user), budget=budget)
    agent = CvAnalystAgent()

    try:
        data = await agent.run({"cv_text": cv_text, "filename": filename}, ctx)
        structured = StructuredProfile.model_validate(data)
        profile = upsert_from_structured(db, user=user, structured=structured)
        if structured.full_name and structured.full_name.strip():
            # Le nom affiché dans la plateforme suit le nom du CV.
            user.full_name = structured.full_name.strip()

        db.add(
            AgentStep(
                run_id=run.id,
                agent=AgentName.CV_ANALYST,
                status=StepStatus.SUCCEEDED,
                cycle=1,
                input_digest={"filename": filename, "chars": len(cv_text)},
                output_digest={
                    "experiences": len(structured.experiences),
                    "languages": len(structured.languages),
                },
                tokens_in=budget.tokens_in,
                tokens_out=budget.tokens_out,
            )
        )
        run.status = RunStatus.SUCCEEDED
        run.tokens_in = budget.tokens_in
        run.tokens_out = budget.tokens_out
        run.cost_usd = budget.cost_usd
        run.llm_calls = budget.calls
        run.output_summary = {"profile_id": str(profile.id), "warnings": structured.warnings}
        run.finished_at = utcnow()
        db.commit()
        db.refresh(profile)
        return profile, structured, run
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        run = db.get(AgentRun, run.id)
        if run is not None:
            run.status = (
                RunStatus.BUDGET_EXCEEDED if isinstance(exc, BudgetExceededError) else RunStatus.FAILED
            )
            run.error = str(exc)[:2000]
            run.finished_at = utcnow()
            db.commit()
        raise


# --------------------------------------------------------------------------- #
# Recherche complète
# --------------------------------------------------------------------------- #
async def execute_full_search(
    db: Session,
    *,
    user: User,
    config: SearchConfig,
    raw_jobs: list[dict[str, Any]] | None = None,
    run: AgentRun | None = None,
) -> AgentRun:
    profile_row = require_active_profile(db, user.id)
    profile = profile_to_schema(profile_row)
    criteria = get_current_criteria(db, config)
    weights = get_weights(db, user.id).as_dict()

    input_summary = {
        "search_config": config.name,
        "criteria_version": config.current_version,
        "cities": criteria.cities,
        "min_match_score": criteria.min_match_score,
    }
    if run is None:
        run = AgentRun(
            user_id=user.id,
            search_config_id=config.id,
            workflow="full_search",
            status=RunStatus.RUNNING,
            input_summary=input_summary,
        )
        db.add(run)
    else:
        run.status = RunStatus.RUNNING
        run.input_summary = input_summary
        run.error = None
    db.commit()
    db.refresh(run)

    try:
        collection_errors: list[str] = []
        if raw_jobs is not None:
            jobs_input = raw_jobs
        else:
            jobs_input, collection_errors = await _collect_jobs(
                criteria,
                limit=int((user.agent_settings or {}).get("max_jobs_per_run") or 0) or None,
            )
        budget = RunBudget()
        ctx = AgentContext(provider=resolve_provider(db, user), budget=budget)
        workflow = build_workflow(ctx)

        state = initial_state(
            run_id=str(run.id),
            user_id=str(user.id),
            profile=profile.model_dump(mode="json"),
            criteria=criteria.model_dump(mode="json"),
            weights=weights,
            raw_jobs=jobs_input,
            overrides=user.agent_settings or {},
        )
        result = await run_workflow(workflow, state)
        final: WorkflowState = result  # type: ignore[assignment]

        company_map = _persist_companies(db, final.get("companies", []))
        job_map = _persist_jobs(db, final.get("jobs", []), company_map)
        _persist_matches(db, final, profile_row, config, job_map, criteria)
        _persist_documents(db, user, profile_row, final, job_map)
        _persist_steps(db, run, final.get("steps", []))

        run.status = RunStatus.SUCCEEDED
        run.tokens_in = budget.tokens_in
        run.tokens_out = budget.tokens_out
        run.cost_usd = budget.cost_usd
        run.llm_calls = budget.calls
        summary = dict(final.get("summary", {}))
        if collection_errors:
            summary["collection_errors"] = collection_errors[:10]
            summary["collection_error_count"] = len(collection_errors)
        run.output_summary = summary
        run.finished_at = utcnow()
        db.commit()
        db.refresh(run)
        return run
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        run = db.get(AgentRun, run.id)
        if run is not None:
            run.status = (
                RunStatus.BUDGET_EXCEEDED if isinstance(exc, BudgetExceededError) else RunStatus.FAILED
            )
            run.error = str(exc)[:2000]
            run.finished_at = utcnow()
            db.commit()
        logger.exception("Run %s en échec", run.id if run else "?")
        return run


async def _collect_jobs(
    criteria: SearchCriteria, limit: int | None = None
) -> tuple[list[dict[str, Any]], list[str]]:
    if not criteria.sources:
        return [], []
    specs = [
        SourceSpec(
            kind=str(s["kind"]),
            identifier=str(s["identifier"]),
            company_name=s.get("company_name"),
        )
        for s in criteria.sources
    ]
    query = SourceQuery(
        keywords=criteria.job_titles,
        city=criteria.cities[0] if criteria.cities else None,
        country=criteria.countries[0].lower() if criteria.countries else None,
        limit=min(limit or criteria.max_jobs_per_run, 20),
    )
    result = await collect(specs, query)
    collected = [job.model_dump(mode="json") for job in result.jobs]
    # Priorise les sources ciblées (ETT/Espagne) avant de plafonner le volume du run,
    # pour que les offres pertinentes ne soient pas évincées par des boards mondiaux.
    priority = {
        "adzuna": 0,
        "francetravail": 1,
        "rss": 2,
        "remotive": 3,
        "jobicy": 4,
        "himalayas": 5,
        "arbeitnow": 6,
        "greenhouse": 7,
        "lever": 8,
        "recruitee": 9,
    }
    collected.sort(key=lambda job: priority.get(str(job.get("source")), 5))
    cap = max(60, min(criteria.max_jobs_per_run, 200))
    return collected[:cap], list(result.errors)


# --------------------------------------------------------------------------- #
# Persistance
# --------------------------------------------------------------------------- #
def _as_date(value: Any) -> date | None:
    """Normalise une date issue de `model_dump(mode="json")` (chaîne ISO)."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _persist_companies(db: Session, companies: list[dict[str, Any]]) -> dict[str, Company]:
    mapping: dict[str, Company] = {}
    for item in companies:
        normalized = strip_legal_suffix(item["name"])
        if not normalized:
            continue
        company = db.scalar(
            select(Company).where(Company.normalized_name == normalized, Company.country == "ES")
        )
        if company is None:
            company = Company(name=item["name"], normalized_name=normalized, country="ES")
            db.add(company)
            db.flush()
        company.city = item.get("city") or company.city
        company.website = item.get("website") or company.website
        company.careers_url = item.get("careers_url") or company.careers_url
        company.sector = item.get("sector") or company.sector
        company.size_estimate = item.get("size_estimate") or company.size_estimate
        company.french_market_link = item.get("french_market_link") or company.french_market_link
        company.confidence = int(item.get("confidence", 0))
        company.status = EvidenceStatus(item.get("status", "unverified"))
        company.french_speaking_flag = company.status in (EvidenceStatus.VERIFIED, EvidenceStatus.INFERRED)
        company.last_verified_at = utcnow()

        for ev in item.get("evidence", []):
            quote = str(ev.get("quote", "")).strip()
            if not quote:
                continue
            exists = db.scalar(
                select(CompanyEvidence).where(
                    CompanyEvidence.company_id == company.id, CompanyEvidence.quote == quote
                )
            )
            if exists is None:
                source_url = ev.get("source_url")
                if is_placeholder_url(source_url):
                    source_url = None
                db.add(
                    CompanyEvidence(
                        company_id=company.id,
                        claim_type=str(ev.get("claim_type", "other")),
                        quote=quote[:2000],
                        source_url=source_url,
                        verified_at=utcnow() if company.status == EvidenceStatus.VERIFIED else None,
                    )
                )
        mapping[normalized] = company
    db.flush()
    return mapping


def _persist_jobs(
    db: Session, jobs: list[dict[str, Any]], company_map: dict[str, Company]
) -> dict[str, Job]:
    mapping: dict[str, Job] = {}
    for item in jobs:
        source = str(item["source"])
        source_url = str(item["source_url"])
        job = db.scalar(select(Job).where(Job.source == source, Job.source_url == source_url))
        if job is None:
            job = Job(source=source, source_url=source_url, title=item["title"], company_name_raw=item["company_name"], description=item["description"], description_hash=description_hash(item["description"]))
            db.add(job)
            db.flush()
        job.title = item["title"]
        job.company_name_raw = item["company_name"]
        job.city = item.get("city")
        job.province = item.get("province")
        job.country = item.get("country", "ES")
        job.published_at = _as_date(item.get("published_at"))
        job.description = item["description"]
        job.description_hash = description_hash(item["description"])
        job.skills = item.get("skills", [])
        job.software = item.get("software", [])
        job.languages = item.get("languages", [])
        job.experience_years_min = item.get("experience_years_min")
        job.seniority = item.get("seniority")
        job.salary_min = item.get("salary_min")
        job.salary_max = item.get("salary_max")
        job.currency = item.get("currency", "EUR")
        job.contract_type = item.get("contract_type")
        job.remote_type = item.get("remote_type")
        job.sector = item.get("sector")
        job.french_required = bool(item.get("french_required"))
        job.french_desired = bool(item.get("french_desired"))
        job.language_of_posting = item.get("language_of_posting")
        job.last_verified_at = utcnow()
        company = company_map.get(strip_legal_suffix(item["company_name"]))
        if company is not None:
            job.company_id = company.id
        mapping[source_url] = job
    db.flush()
    return mapping


def _persist_matches(
    db: Session,
    final: WorkflowState,
    profile: Profile,
    config: SearchConfig,
    job_map: dict[str, Job],
    criteria: SearchCriteria,
) -> None:
    for item in final.get("matches", []):
        job = job_map.get(item["job"]["source_url"])
        if job is None:
            continue
        match = db.scalar(
            select(JobMatch).where(
                JobMatch.job_id == job.id,
                JobMatch.profile_id == profile.id,
                JobMatch.search_config_id == config.id,
            )
        )
        if match is None:
            match = JobMatch(job_id=job.id, profile_id=profile.id, search_config_id=config.id)
            db.add(match)
        match.score = item["score"]
        match.subscores = item["subscores"]
        match.weights_snapshot = item["weights_snapshot"]
        match.matched_skills = item.get("matched_skills", [])
        match.missing_skills = item.get("missing_skills", [])
        match.strengths = item.get("strengths", [])
        match.weaknesses = item.get("weaknesses", [])
        match.rationale = item.get("rationale")
        match.recommendation = Recommendation(item.get("recommendation", "consider"))
        match.score_flags = item.get("score_flags", [])

        job.status = (
            JobStatus.SHORTLISTED if item["score"] >= criteria.min_match_score else JobStatus.MATCHED
        )
    db.flush()


def _next_version(db: Session, user_id: uuid.UUID, job_id: uuid.UUID, kind: DocumentKind, language: str) -> int:
    latest = db.scalar(
        select(func.max(Document.version)).where(
            Document.user_id == user_id,
            Document.job_id == job_id,
            Document.kind == kind,
            Document.language == language,
        )
    )
    return int(latest or 0) + 1


def _persist_documents(
    db: Session,
    user: User,
    profile: Profile,
    final: WorkflowState,
    job_map: dict[str, Job],
) -> list[Document]:
    contact = document_contact(profile)
    if profile.headline and "full_name" not in contact:
        contact["full_name"] = contact.get("full_name") or (profile.contact or {}).get("full_name")

    created: list[Document] = []
    for entry in final.get("documents", []):
        job = job_map.get(entry["job"]["source_url"])
        if job is None or not entry.get("cv"):
            continue

        cv = GeneratedCv.model_validate(entry["cv"])
        contact_for_cv = dict(contact)
        contact_for_cv["full_name"] = contact_for_cv.get("full_name") or (profile.contact or {}).get("full_name")
        cv_bytes = render_cv_docx(cv, contact_for_cv)
        cv_path, cv_sha = save_document(cv_bytes, "docx")
        cv_version = _next_version(db, user.id, job.id, DocumentKind.CV, entry["language"])

        document = Document(
            user_id=user.id,
            job_id=job.id,
            kind=DocumentKind.CV,
            language=entry["language"],
            version=cv_version,
            format=DocumentFormat.DOCX,
            file_path=relative_to_storage(cv_path),
            file_sha256=cv_sha,
            content=cv.model_dump(mode="json"),
            ats_score=(entry.get("ats") or {}).get("score"),
        )
        db.add(document)
        db.flush()
        created.append(document)

        pdf_bytes = render_cv_pdf(cv, contact_for_cv)
        pdf_path, pdf_sha = save_document(pdf_bytes, "pdf")
        pdf_document = Document(
            user_id=user.id,
            job_id=job.id,
            kind=DocumentKind.CV,
            language=entry["language"],
            version=cv_version,
            format=DocumentFormat.PDF,
            file_path=relative_to_storage(pdf_path),
            file_sha256=pdf_sha,
            content=cv.model_dump(mode="json"),
            ats_score=(entry.get("ats") or {}).get("score"),
        )
        db.add(pdf_document)
        db.flush()
        created.append(pdf_document)

        ats = entry.get("ats")
        if ats:
            db.add(
                AtsEvaluation(
                    document_id=document.id,
                    cycle=max(1, min(3, int(entry.get("cycle", 1)))),
                    score=int(ats.get("score", 0)),
                    breakdown=ats.get("breakdown", {}),
                    issues=ats.get("issues", []),
                    missing_keywords=ats.get("missing_keywords", []),
                )
            )

        letter_data = entry.get("letter")
        if letter_data:
            letter = CoverLetterOutput.model_validate(letter_data)
            letter_bytes = render_letter_docx(letter, contact, job.company_name_raw)
            letter_path, letter_sha = save_document(letter_bytes, "docx")
            letter_version = _next_version(
                db, user.id, job.id, DocumentKind.COVER_LETTER, entry["language"]
            )
            letter_document = Document(
                user_id=user.id,
                job_id=job.id,
                kind=DocumentKind.COVER_LETTER,
                language=entry["language"],
                version=letter_version,
                format=DocumentFormat.DOCX,
                file_path=relative_to_storage(letter_path),
                file_sha256=letter_sha,
                content=letter.model_dump(mode="json"),
            )
            db.add(letter_document)
            db.flush()
            created.append(letter_document)

            letter_pdf = render_letter_pdf(letter, contact, job.company_name_raw)
            letter_pdf_path, letter_pdf_sha = save_document(letter_pdf, "pdf")
            letter_pdf_document = Document(
                user_id=user.id,
                job_id=job.id,
                kind=DocumentKind.COVER_LETTER,
                language=entry["language"],
                version=letter_version,
                format=DocumentFormat.PDF,
                file_path=relative_to_storage(letter_pdf_path),
                file_sha256=letter_pdf_sha,
                content=letter.model_dump(mode="json"),
            )
            db.add(letter_pdf_document)
            db.flush()
            created.append(letter_pdf_document)
    db.flush()
    return created


def _persist_steps(db: Session, run: AgentRun, steps: list[dict[str, Any]]) -> None:
    for step in steps:
        try:
            agent = AgentName(step["agent"])
        except ValueError:
            continue
        db.add(
            AgentStep(
                run_id=run.id,
                agent=agent,
                status=StepStatus(step.get("status", "succeeded")),
                cycle=int(step.get("cycle", 1)),
                input_digest=step.get("digest", {}),
                output_digest={},
                tokens_in=int(step.get("tokens_in", 0)),
                tokens_out=int(step.get("tokens_out", 0)),
                latency_ms=step.get("latency_ms"),
                error=step.get("error"),
            )
        )


def get_run(db: Session, user_id: uuid.UUID, run_id: uuid.UUID) -> AgentRun:
    run = db.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == user_id))
    if run is None:
        raise NotFoundError("Run introuvable.")
    return run
