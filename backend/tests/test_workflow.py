"""Tests du workflow LangGraph (mode mock, sans réseau)."""

from __future__ import annotations

from datetime import date

import pytest

from app.agents.base import AgentContext
from app.graph.state import WorkflowState
from app.graph.workflow import build_workflow, initial_state, run_workflow
from app.llm.budget import RunBudget
from app.llm.mock import MockProvider
from app.schemas.agents import NormalizedJob
from app.schemas.criteria import SearchCriteria
from app.schemas.profile import StructuredProfile

PROFILE = StructuredProfile.model_validate(
    {
        "full_name": "Camille Dupont",
        "headline": "Comptable senior",
        "summary": "Comptabilité générale, clôture mensuelle, reporting IFRS.",
        "years_experience_total": 8.0,
        "experiences": [
            {
                "company": "Groupe Iberia",
                "title": "Financial Accountant",
                "city": "Madrid",
                "country": "ES",
                "start": "2018-01",
                "end": None,
                "is_current": True,
                "sector": "accounting",
                "missions": ["Clôture mensuelle", "Comptes fournisseurs"],
            }
        ],
        "skills": {
            "accounting": ["general ledger", "accounts payable", "month end close"],
            "finance": ["budgeting", "forecasting"],
            "audit_tax": ["vat"],
            "reporting": ["financial reporting"],
        },
        "software": [
            {"name": "SAP", "level": "advanced"},
            {"name": "Excel", "level": "expert"},
        ],
        "languages": [
            {"language": "fr", "level": "C1"},
            {"language": "es", "level": "B2"},
            {"language": "en", "level": "B2"},
        ],
    }
)

JOB = NormalizedJob.model_validate(
    {
        "source": "greenhouse",
        "source_url": "https://example.com/jobs/accountant",
        "title": "Financial Accountant",
        "company_name": "Groupe Iberia",
        "city": "Madrid",
        "country": "ES",
        "published_at": date.today().isoformat(),
        "description": (
            "Comptabilité générale, SAP, Excel, clôture mensuelle. "
            "Français exigé, espagnol apprécié."
        ),
        "skills": ["general ledger", "accounts payable", "month end close"],
        "software": ["SAP", "Excel"],
        "languages": [{"language": "fr", "level": "B2", "required": True}],
        "experience_years_min": 5.0,
        "seniority": "senior",
        "sector": "accounting",
        "french_required": True,
        "language_of_posting": "fr",
    }
)


def _state(raw_jobs: list[dict], **overrides) -> WorkflowState:
    criteria = SearchCriteria(min_match_score=0, max_jobs_per_run=10)
    return initial_state(
        run_id="run-test",
        user_id="user-test",
        profile=PROFILE.model_dump(mode="json"),
        criteria=criteria.model_dump(mode="json"),
        weights={},
        raw_jobs=raw_jobs,
        overrides={
            "max_ats_cycles": 1,
            "max_qc_retries": 0,
            "max_documents_per_run": 1,
            **overrides,
        },
    )


def _context() -> AgentContext:
    return AgentContext(provider=MockProvider(), budget=RunBudget())


def test_initial_state_applies_overrides() -> None:
    state = _state([], max_ats_cycles=2, ats_target_score=90, max_jobs_per_run=7)
    assert state["max_ats_cycles"] == 2
    assert state["ats_target"] == 90
    assert state["max_jobs"] == 7
    assert state["ats_cycle"] == 0


@pytest.mark.asyncio
async def test_workflow_without_jobs_ends_early() -> None:
    workflow = build_workflow(_context())
    result = await run_workflow(workflow, _state([]))

    assert result["summary"]["jobs_accepted"] == 0
    assert result["summary"]["documents"] == 0
    assert result["documents"] == []
    assert [step["agent"] for step in result["steps"]][:3] == [
        "company_hunter",
        "job_hunter",
        "job_matcher",
    ]


@pytest.mark.asyncio
async def test_workflow_generates_cv_letters_and_passes_qc() -> None:
    workflow = build_workflow(_context())
    result = await run_workflow(workflow, _state([JOB.model_dump(mode="json")]))

    summary = result["summary"]
    assert summary["jobs_accepted"] == 1
    assert summary["matches"] == 1
    assert summary["selected"] == 1
    assert summary["cv_generated"] >= 1
    assert summary["letters"] >= 1
    assert summary["ats_cycle"] >= 1
    assert summary["documents"] == len(result["documents"])

    for document in result["documents"]:
        assert document["cv"]
        assert document["ats"]["score"] >= 0
        assert document["ats"]["score"] <= 100

    agents = {step["agent"] for step in result["steps"]}
    assert {
        "company_hunter",
        "job_hunter",
        "job_matcher",
        "cv_optimizer",
        "ats_evaluator",
        "cover_letter",
        "quality_controller",
    } <= agents


@pytest.mark.asyncio
async def test_ats_loop_respects_max_cycles() -> None:
    workflow = build_workflow(_context())
    result = await run_workflow(
        workflow,
        _state(
            [JOB.model_dump(mode="json")],
            max_ats_cycles=2,
            max_qc_retries=0,
        ),
    )
    assert result["ats_cycle"] <= 2