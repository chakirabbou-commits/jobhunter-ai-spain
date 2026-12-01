"""État partagé du workflow LangGraph."""

from __future__ import annotations

from typing import Any, TypedDict


class WorkflowState(TypedDict, total=False):
    run_id: str
    user_id: str
    profile: dict[str, Any]
    criteria: dict[str, Any]
    weights: dict[str, float]
    raw_jobs: list[dict[str, Any]]
    companies: list[dict[str, Any]]
    jobs: list[dict[str, Any]]
    matches: list[dict[str, Any]]
    selected: list[dict[str, Any]]
    documents: list[dict[str, Any]]
    steps: list[dict[str, Any]]
    errors: list[str]

    ats_cycle: int
    qc_retries: int
    ats_target: int
    max_ats_cycles: int
    max_qc_retries: int
    max_documents: int
    max_jobs: int

    needs_ats_revision: bool
    needs_qc_revision: bool
    summary: dict[str, Any]
