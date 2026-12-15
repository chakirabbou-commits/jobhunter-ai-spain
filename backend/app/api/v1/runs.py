"""Exécution et suivi des runs d'agents."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import ConflictError
from app.db.models import AgentRun, Profile, RunStatus, SearchConfig, User, utcnow
from app.db.session import SessionLocal
from app.documents.parse import extract_text
from app.documents.storage import resolve_storage_path
from app.schemas.api import RunCreate, RunDetail, RunOut, StepOut
from app.services import audit, criteria_service, profile_service, run_service

router = APIRouter(prefix="/runs", tags=["runs"])


def _spawn_full_search(run_id: uuid.UUID) -> None:
    """Lance la recherche lourde dans un processus séparé (l'API ne se bloque plus)."""
    backend_dir = Path(__file__).resolve().parents[3]
    script = backend_dir / "scripts" / "run_once.py"
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(backend_dir) + (os.pathsep + existing if existing else "")
    kwargs: dict = {
        "cwd": str(backend_dir),
        "env": env,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    subprocess.Popen([sys.executable, str(script), str(run_id)], **kwargs)


@router.post("", response_model=RunOut, status_code=status.HTTP_202_ACCEPTED)
def create_run(
    payload: RunCreate,
    user: CurrentUser,
    db: DbSession,
    background: BackgroundTasks,
) -> RunOut:
    if payload.workflow == "full_search":
        if payload.search_config_id:
            config = criteria_service.get_config(db, user.id, uuid.UUID(payload.search_config_id))
        else:
            config = criteria_service.get_or_create_default(db, user)
    else:
        config = None
        if not payload.profile_id:
            raise ConflictError("profile_id est requis pour une analyse de CV.")

    run = AgentRun(
        user_id=user.id,
        search_config_id=config.id if config else None,
        workflow=payload.workflow,
        status=RunStatus.PENDING,
        input_summary={"workflow": payload.workflow},
    )
    db.add(run)
    audit.log(db, user_id=user.id, action="run.create", entity="agent_run", entity_id=run.id)
    db.commit()
    db.refresh(run)

    if payload.workflow == "full_search":
        _spawn_full_search(run.id)
    else:
        background.add_task(
            _execute_background,
            str(run.id),
            str(user.id),
            str(config.id) if config else None,
            payload.workflow,
            payload.profile_id,
        )
    return out(RunOut, run)


async def _execute_background(
    run_id: str,
    user_id: str,
    config_id: str | None,
    workflow: str,
    profile_id: str | None,
) -> None:
    db = SessionLocal()
    try:
        user = db.get(User, uuid.UUID(user_id))
        run = db.get(AgentRun, uuid.UUID(run_id))
        if user is None or run is None:
            return

        if workflow == "full_search" and config_id:
            config = db.get(SearchConfig, uuid.UUID(config_id))
            if config is None:
                run.status = RunStatus.FAILED
                run.error = "Profil de recherche introuvable."
                db.commit()
                return
            await run_service.execute_full_search(db, user=user, config=config, run=run)
        elif workflow == "cv_analysis" and profile_id:
            profile = db.get(Profile, uuid.UUID(profile_id))
            if profile is None or profile.user_id != user.id or not profile.original_cv_path:
                run.status = RunStatus.FAILED
                run.error = "CV original introuvable."
                db.commit()
                return
            path = resolve_storage_path(profile.original_cv_path)
            fmt = "pdf" if path.suffix.lower() == ".pdf" else "docx"
            text = extract_text(path, fmt)
            run.status = RunStatus.RUNNING
            db.commit()
            try:
                await run_service.execute_cv_analysis(
                    db, user=user, cv_text=text, filename=profile.original_cv_filename or path.name
                )
                run.status = RunStatus.SUCCEEDED
                run.finished_at = utcnow()
                db.commit()
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                run = db.get(AgentRun, uuid.UUID(run_id))
                if run:
                    run.status = RunStatus.FAILED
                    run.error = str(exc)[:2000]
                    run.finished_at = utcnow()
                    db.commit()
    finally:
        db.close()


@router.get("", response_model=list[RunOut])
def list_runs(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(50, ge=1, le=200),
) -> list[RunOut]:
    runs = db.scalars(
        select(AgentRun)
        .where(AgentRun.user_id == user.id)
        .order_by(AgentRun.started_at.desc())
        .limit(limit)
    ).all()
    return out(list[RunOut], list(runs))


@router.get("/{run_id}", response_model=RunDetail)
def get_run(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> RunDetail:
    run = run_service.get_run(db, user.id, run_id)
    detail = out(RunDetail, run)
    detail.steps = out(list[StepOut], run.steps)
    detail.output_summary = run.output_summary or {}
    return detail


@router.post("/{run_id}/cancel", response_model=RunOut)
def cancel_run(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> RunOut:
    run = run_service.get_run(db, user.id, run_id)
    if run.status in (RunStatus.SUCCEEDED, RunStatus.FAILED):
        raise ConflictError("Ce run est déjà terminé.")
    run.status = RunStatus.CANCELLED
    run.finished_at = utcnow()
    audit.log(db, user_id=user.id, action="run.cancel", entity="agent_run", entity_id=run.id)
    db.commit()
    db.refresh(run)
    return out(RunOut, run)


@router.get("/{run_id}/cost")
def run_cost(run_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    run = run_service.get_run(db, user.id, run_id)
    return {
        "run_id": str(run.id),
        "tokens_in": run.tokens_in,
        "tokens_out": run.tokens_out,
        "total_tokens": run.tokens_in + run.tokens_out,
        "cost_usd": float(run.cost_usd),
        "llm_calls": run.llm_calls,
        "steps": [
            {
                "agent": step.agent.value,
                "cycle": step.cycle,
                "tokens_in": step.tokens_in,
                "tokens_out": step.tokens_out,
                "latency_ms": step.latency_ms,
            }
            for step in run.steps
        ],
    }
