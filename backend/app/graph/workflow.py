"""Workflow LangGraph — orchestration des 10 agents.

Graphe :
    company_hunter → job_hunter → job_matcher → select
        └─(aucune offre)──────────────────────────────→ END
    select → cv_optimizer → ats_evaluator
        ├─(score < cible ∧ cycle < max)──→ cv_optimizer
        └─(sinon)────────────────────────→ cover_letter
    cover_letter → quality_controller
        ├─(bloquant ∧ reprise < max)─────→ cv_optimizer
        └─(sinon)────────────────────────→ finalize → END

Les agents ne s'appellent jamais entre eux : tout passe par cet état.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable

from app.agents.application_manager import ApplicationManagerAgent
from app.agents.ats_evaluator import AtsEvaluatorAgent
from app.agents.company_hunter import CompanyHunterAgent
from app.agents.cover_letter import CoverLetterAgent
from app.agents.cv_optimizer import CvOptimizerAgent
from app.agents.job_hunter import JobHunterAgent
from app.agents.job_matcher import JobMatcherAgent
from app.agents.quality_controller import QualityControllerAgent
from app.agents.base import AgentContext
from app.core.config import settings
from app.db.models import AgentName
from app.graph.state import WorkflowState
from app.schemas.criteria import SearchCriteria

logger = logging.getLogger(__name__)

try:  # LangGraph est la cible ; le repli séquentiel garantit la portabilité.
    from langgraph.graph import END, StateGraph

    HAS_LANGGRAPH = True
except ImportError:  # pragma: no cover
    HAS_LANGGRAPH = False
    END = "__end__"
    StateGraph = None  # type: ignore[assignment]


def primary_language(job: dict[str, Any]) -> str:
    return "fr" if job.get("language_of_posting") == "fr" else "es"


async def run_workflow(workflow: Any, state: WorkflowState) -> WorkflowState:
    """Exécute un graphe compilé (LangGraph) ou le repli séquentiel."""
    if hasattr(workflow, "ainvoke"):
        return await workflow.ainvoke(state)  # type: ignore[no-any-return]
    if hasattr(workflow, "invoke"):
        return workflow.invoke(state)  # type: ignore[no-any-return]
    result = workflow(state)
    if hasattr(result, "__await__"):
        result = await result
    return result  # type: ignore[no-any-return]


def _step(
    *,
    agent: AgentName,
    cycle: int,
    started: float,
    tokens_before: tuple[int, int],
    budget,
    status: str = "succeeded",
    error: str | None = None,
    digest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tokens_in = budget.tokens_in - tokens_before[0]
    tokens_out = budget.tokens_out - tokens_before[1]
    return {
        "agent": agent.value,
        "status": status,
        "cycle": cycle,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "error": error,
        "digest": digest or {},
    }


def build_workflow(ctx: AgentContext) -> Callable[[WorkflowState], Any]:
    """Construit et compile le graphe, lié à un contexte (provider + budget)."""

    company_agent = CompanyHunterAgent()
    job_hunter_agent = JobHunterAgent()
    matcher_agent = JobMatcherAgent()
    cv_agent = CvOptimizerAgent()
    ats_agent = AtsEvaluatorAgent()
    letter_agent = CoverLetterAgent()
    qc_agent = QualityControllerAgent()

    async def company_hunter_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        samples = [
            {
                "company_name": job.get("company_name"),
                "description": job.get("description"),
                "source_url": job.get("source_url"),
                "city": job.get("city"),
                "title": job.get("title"),
            }
            for job in state.get("raw_jobs", [])
        ]
        output = await company_agent.run(
            {"criteria": state.get("criteria", {}), "job_samples": samples}, ctx
        )
        return {
            "companies": output.get("companies", []),
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.COMPANY_HUNTER,
                    cycle=1,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"companies": len(output.get("companies", []))},
                )
            ],
        }

    async def job_hunter_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        output = await job_hunter_agent.run(
            {"criteria": state.get("criteria", {}), "raw_jobs": state.get("raw_jobs", [])}, ctx
        )
        return {
            "jobs": output.get("jobs", []),
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.JOB_HUNTER,
                    cycle=1,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={
                        "accepted": output.get("accepted_count", 0),
                        "rejected": output.get("rejected_count", 0),
                    },
                )
            ],
        }

    async def job_matcher_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        output = await matcher_agent.run(
            {
                "profile": state.get("profile", {}),
                "criteria": state.get("criteria", {}),
                "weights": state.get("weights", {}),
                "jobs": state.get("jobs", []),
                "max_jobs": int(state.get("max_jobs") or settings.max_jobs_per_run),
            },
            ctx,
        )
        return {
            "matches": output.get("matches", []),
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.JOB_MATCHER,
                    cycle=1,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"matches": len(output.get("matches", []))},
                )
            ],
        }

    async def select_node(state: WorkflowState) -> dict[str, Any]:
        criteria = SearchCriteria.model_validate(state.get("criteria", {}))
        matches = [
            m for m in state.get("matches", []) if float(m.get("score", 0)) >= criteria.min_match_score
        ]
        matches.sort(key=lambda m: float(m.get("score", 0)), reverse=True)
        selected = matches[: int(state.get("max_documents") or settings.max_documents_per_run)]

        documents: list[dict[str, Any]] = []
        for match in selected:
            job = match["job"]
            primary = primary_language(job)
            languages = [primary]
            secondary = "es" if primary == "fr" else "fr"
            if secondary != primary:
                languages.append(secondary)
            for language in languages:
                documents.append(
                    {
                        "job": job,
                        "match": match,
                        "language": language,
                        "is_primary": language == primary,
                        "cv": None,
                        "ats": None,
                        "letter": None,
                        "qc": None,
                        "cycle": 0,
                        "needs_revision": False,
                        "previous_issues": [],
                    }
                )

        return {"selected": selected, "documents": documents}

    async def cv_optimizer_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        documents = []
        generated = 0
        for doc in state.get("documents", []):
            if doc.get("cv") is None or doc.get("needs_revision"):
                cv = await cv_agent.run(
                    {
                        "profile": state.get("profile", {}),
                        "job": doc["job"],
                        "language": doc["language"],
                        "previous_issues": doc.get("previous_issues", []),
                    },
                    ctx,
                )
                generated += 1
                doc = {**doc, "cv": cv, "ats": None, "needs_revision": False, "previous_issues": []}
            documents.append(doc)
        return {
            "documents": documents,
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.CV_OPTIMIZER,
                    cycle=state.get("ats_cycle", 0) + 1,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"documents_generated": generated},
                )
            ],
        }

    async def ats_evaluator_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        documents = []
        revisions = 0
        for doc in state.get("documents", []):
            if not doc.get("cv"):
                documents.append(doc)
                continue
            report = await ats_agent.run(
                {
                    "cv": doc["cv"],
                    "job": doc["job"],
                    "cycle": doc.get("cycle", 0) + 1,
                    "target": state.get("ats_target", settings.ats_target_score),
                },
                ctx,
            )
            needs = bool(report.get("needs_revision"))
            revisions += int(needs)
            documents.append(
                {
                    **doc,
                    "ats": report,
                    "cycle": doc.get("cycle", 0) + 1,
                    "needs_revision": needs,
                    "previous_issues": [i.get("issue") for i in report.get("issues", [])],
                }
            )
        cycle = state.get("ats_cycle", 0) + 1
        return {
            "documents": documents,
            "ats_cycle": cycle,
            "needs_ats_revision": revisions > 0 and cycle < state.get("max_ats_cycles", settings.max_ats_cycles),
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.ATS_EVALUATOR,
                    cycle=cycle,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"revisions_requested": revisions},
                )
            ],
        }

    async def cover_letter_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        documents = []
        written = 0
        for doc in state.get("documents", []):
            if doc.get("is_primary") and doc.get("cv") and not doc.get("letter"):
                company = next(
                    (
                        c
                        for c in state.get("companies", [])
                        if c.get("name", "").lower() == str(doc["job"].get("company_name", "")).lower()
                    ),
                    {"name": doc["job"].get("company_name")},
                )
                letter = await letter_agent.run(
                    {
                        "profile": state.get("profile", {}),
                        "job": doc["job"],
                        "company": company,
                        "language": doc["language"],
                    },
                    ctx,
                )
                written += 1
                doc = {**doc, "letter": letter}
            documents.append(doc)
        return {
            "documents": documents,
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.COVER_LETTER,
                    cycle=state.get("ats_cycle", 1),
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"letters_written": written},
                )
            ],
        }

    async def quality_controller_node(state: WorkflowState) -> dict[str, Any]:
        started = time.perf_counter()
        before = (ctx.budget.tokens_in, ctx.budget.tokens_out)
        documents = []
        blocking = 0
        for doc in state.get("documents", []):
            if not doc.get("cv") or not doc.get("letter"):
                documents.append(doc)
                continue
            report = await qc_agent.run(
                {
                    "profile": state.get("profile", {}),
                    "cv": doc["cv"],
                    "job": doc["job"],
                    "letter_body": doc["letter"].get("body", ""),
                },
                ctx,
            )
            has_blocking = bool(report.get("blocking_issues"))
            blocking += int(has_blocking)
            documents.append(
                {
                    **doc,
                    "qc": report,
                    "needs_revision": has_blocking,
                    "previous_issues": doc.get("previous_issues", [])
                    + [i.get("reason") for i in report.get("blocking_issues", [])],
                }
            )

        retries = state.get("qc_retries", 0)
        can_retry = blocking > 0 and retries < state.get("max_qc_retries", settings.max_qc_retries)
        return {
            "documents": documents,
            "qc_retries": retries + 1,
            "needs_qc_revision": can_retry,
            "steps": state.get("steps", [])
            + [
                _step(
                    agent=AgentName.QUALITY_CONTROLLER,
                    cycle=retries + 1,
                    started=started,
                    tokens_before=before,
                    budget=ctx.budget,
                    digest={"blocking": blocking, "retry": can_retry},
                )
            ],
        }

    async def finalize_node(state: WorkflowState) -> dict[str, Any]:
        documents = state.get("documents", [])
        summary = {
            "jobs_collected": len(state.get("raw_jobs", [])),
            "jobs_accepted": len(state.get("jobs", [])),
            "companies": len(state.get("companies", [])),
            "matches": len(state.get("matches", [])),
            "selected": len(state.get("selected", [])),
            "documents": len(documents),
            "cv_generated": sum(1 for d in documents if d.get("cv")),
            "letters": sum(1 for d in documents if d.get("letter")),
            "qc_approved": sum(1 for d in documents if d.get("qc") and d["qc"].get("passed")),
            "ats_cycle": state.get("ats_cycle", 0),
        }
        return {"summary": summary}

    def after_select(state: WorkflowState) -> str:
        return "cv_optimizer" if state.get("documents") else "finalize"

    def after_ats(state: WorkflowState) -> str:
        return "cv_optimizer" if state.get("needs_ats_revision") else "cover_letter"

    def after_qc(state: WorkflowState) -> str:
        return "cv_optimizer" if state.get("needs_qc_revision") else "finalize"

    if not HAS_LANGGRAPH:  # pragma: no cover - repli
        async def run_sequential(state: WorkflowState) -> WorkflowState:
            current: WorkflowState = dict(state)  # type: ignore[assignment]
            current.update(await company_hunter_node(current))
            current.update(await job_hunter_node(current))
            current.update(await job_matcher_node(current))
            current.update(await select_node(current))
            if not current.get("documents"):
                current.update(await finalize_node(current))
                return current
            current.update(await cv_optimizer_node(current))
            while True:
                current.update(await ats_evaluator_node(current))
                if not current.get("needs_ats_revision"):
                    break
                current.update(await cv_optimizer_node(current))
            current.update(await cover_letter_node(current))
            while True:
                current.update(await quality_controller_node(current))
                if not current.get("needs_qc_revision"):
                    break
                current.update(await cv_optimizer_node(current))
                current.update(await ats_evaluator_node(current))
                current.update(await cover_letter_node(current))
            current.update(await finalize_node(current))
            return current

        return run_sequential  # type: ignore[return-value]

    graph = StateGraph(WorkflowState)
    graph.add_node("company_hunter", company_hunter_node)
    graph.add_node("job_hunter", job_hunter_node)
    graph.add_node("job_matcher", job_matcher_node)
    graph.add_node("select", select_node)
    graph.add_node("cv_optimizer", cv_optimizer_node)
    graph.add_node("ats_evaluator", ats_evaluator_node)
    graph.add_node("cover_letter", cover_letter_node)
    graph.add_node("quality_controller", quality_controller_node)
    graph.add_node("finalize", finalize_node)

    graph.set_entry_point("company_hunter")
    graph.add_edge("company_hunter", "job_hunter")
    graph.add_edge("job_hunter", "job_matcher")
    graph.add_edge("job_matcher", "select")
    graph.add_conditional_edges(
        "select", after_select, {"cv_optimizer": "cv_optimizer", "finalize": "finalize"}
    )
    graph.add_edge("cv_optimizer", "ats_evaluator")
    graph.add_conditional_edges(
        "ats_evaluator", after_ats, {"cv_optimizer": "cv_optimizer", "cover_letter": "cover_letter"}
    )
    graph.add_edge("cover_letter", "quality_controller")
    graph.add_conditional_edges(
        "quality_controller", after_qc, {"cv_optimizer": "cv_optimizer", "finalize": "finalize"}
    )
    graph.add_edge("finalize", END)

    compiled = graph.compile()
    return compiled  # type: ignore[return-value]


def initial_state(
    *,
    run_id: str,
    user_id: str,
    profile: dict[str, Any],
    criteria: dict[str, Any],
    weights: dict[str, float],
    raw_jobs: list[dict[str, Any]],
    overrides: dict[str, Any] | None = None,
) -> WorkflowState:
    overrides = overrides or {}
    return WorkflowState(
        run_id=run_id,
        user_id=user_id,
        profile=profile,
        criteria=criteria,
        weights=weights,
        raw_jobs=raw_jobs,
        companies=[],
        jobs=[],
        matches=[],
        selected=[],
        documents=[],
        steps=[],
        errors=[],
        ats_cycle=0,
        qc_retries=0,
        ats_target=int(overrides.get("ats_target_score", settings.ats_target_score)),
        max_ats_cycles=int(overrides.get("max_ats_cycles", settings.max_ats_cycles)),
        max_qc_retries=int(overrides.get("max_qc_retries", settings.max_qc_retries)),
        max_documents=int(overrides.get("max_documents_per_run", settings.max_documents_per_run)),
        max_jobs=int(overrides.get("max_jobs_per_run", settings.max_jobs_per_run)),
    )
