"""Génération ciblée : un clic « Valider » sur une offre produit CV + lettre."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.agents.ats_evaluator import AtsEvaluatorAgent
from app.agents.base import AgentContext
from app.agents.cover_letter import CoverLetterAgent
from app.agents.cv_optimizer import CvOptimizerAgent
from app.core.config import settings
from app.db.models import AgentRun, Job, JobStatus, RunStatus, SearchConfig, User, utcnow
from app.graph.workflow import primary_language
from app.llm.budget import RunBudget
from app.services import criteria_service, job_service
from app.services.profile_service import require_active_profile
from app.services.run_service import _persist_documents, resolve_provider
from app.services.serializers import profile_to_schema


def _max_cycles(user: User) -> int:
    value = int((user.agent_settings or {}).get("max_ats_cycles") or settings.max_ats_cycles)
    return max(1, min(5, value))


async def prepare_documents_for_job(
    db: Session,
    *,
    user: User,
    job: Job,
    languages: list[str] | None = None,
) -> dict[str, Any]:
    """Génère un CV adapté (FR + ES) et une lettre pour une offre précise."""
    profile_row = require_active_profile(db, user.id)
    profile = profile_to_schema(profile_row)

    match = job_service.rematch(db, user=user, job=job)
    config = (
        db.get(SearchConfig, match.search_config_id)
        if match.search_config_id
        else criteria_service.get_or_create_default(db, user)
    )
    normalized = job_service.job_to_normalized(job)
    job_payload = normalized.model_dump(mode="json")
    primary = primary_language(job_payload)
    allowed = {"fr", "es", "en"}
    requested = [code.lower() for code in (languages or []) if code.lower() in allowed]
    target_languages = requested or ["fr", "es", "en"]

    run = AgentRun(
        user_id=user.id,
        search_config_id=config.id if config else None,
        workflow="job_preparation",
        status=RunStatus.RUNNING,
        input_summary={"job_id": str(job.id), "title": job.title, "company": job.company_name_raw},
    )
    db.add(run)
    db.flush()

    budget = RunBudget()
    ctx = AgentContext(provider=resolve_provider(db, user), budget=budget)
    documents: list[dict[str, Any]] = []

    try:
        for language in target_languages:
            is_primary = language == primary
            previous_issues: list[str] = []
            cv = await CvOptimizerAgent().run(
                {
                    "profile": profile.model_dump(mode="json"),
                    "job": job_payload,
                    "language": language,
                    "previous_issues": previous_issues,
                },
                ctx,
            )

            ats: dict[str, Any] | None = None
            cycle = 0
            max_cycles = _max_cycles(user)
            while cycle < max_cycles:
                cycle += 1
                ats = await AtsEvaluatorAgent().run(
                    {
                        "cv": cv,
                        "job": job_payload,
                        "cycle": cycle,
                        "target": int(
                            (user.agent_settings or {}).get("ats_target_score")
                            or settings.ats_target_score
                        ),
                    },
                    ctx,
                )
                if not ats.get("needs_revision"):
                    break
                previous_issues = [item.get("issue", "") for item in ats.get("issues", [])]
                cv = await CvOptimizerAgent().run(
                    {
                        "profile": profile.model_dump(mode="json"),
                        "job": job_payload,
                        "language": language,
                        "previous_issues": previous_issues,
                    },
                    ctx,
                )

            letter: dict[str, Any] | None = None
            letter = await CoverLetterAgent().run(
                {
                    "profile": profile.model_dump(mode="json"),
                    "job": job_payload,
                    "company": job.company_name_raw,
                    "language": language,
                },
                ctx,
            )

            documents.append(
                {
                    "job": job_payload,
                    "language": language,
                    "is_primary": is_primary,
                    "cv": cv,
                    "ats": ats,
                    "letter": letter,
                    "qc": None,
                    "cycle": cycle,
                    "needs_revision": False,
                    "previous_issues": previous_issues,
                }
            )

        persisted = _persist_documents(
            db,
            user,
            profile_row,
            {"documents": documents},
            {normalized.source_url: job},
        )

        job.status = JobStatus.SHORTLISTED
        run.status = RunStatus.SUCCEEDED
        run.tokens_in = budget.tokens_in
        run.tokens_out = budget.tokens_out
        run.cost_usd = budget.cost_usd
        run.llm_calls = budget.calls
        run.output_summary = {
            "job_id": str(job.id),
            "documents": len(persisted),
            "languages": target_languages,
            "primary_language": primary,
            "ats_scores": [entry.get("ats", {}).get("score") for entry in documents],
        }
        run.finished_at = utcnow()
        db.commit()
        for document in persisted:
            db.refresh(document)

        return {
            "run_id": str(run.id),
            "match_id": str(match.id),
            "job_id": str(job.id),
            "score": float(match.score),
            "recommendation": match.recommendation.value if match.recommendation else None,
            "documents": [
                {
                    "id": str(document.id),
                    "kind": document.kind.value,
                    "language": document.language,
                    "version": document.version,
                    "format": document.format.value,
                    "ats_score": document.ats_score,
                }
                for document in persisted
            ],
            "tokens_in": budget.tokens_in,
            "tokens_out": budget.tokens_out,
        }
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        failed = db.get(AgentRun, run.id)
        if failed is not None:
            failed.status = RunStatus.FAILED
            failed.error = str(exc)[:2000]
            failed.finished_at = utcnow()
            db.commit()
        raise