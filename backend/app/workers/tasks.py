"""Tâches Celery — mêmes services que l'API, exécution hors requête HTTP."""

from __future__ import annotations

import asyncio
import logging
import uuid

from app.db.models import AgentRun, Profile, RunStatus, SearchConfig, User, utcnow
from app.db.session import SessionLocal
from app.documents.parse import extract_text
from app.documents.storage import resolve_storage_path
from app.services import run_service
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _fail(db, run_id: uuid.UUID, message: str) -> None:
    run = db.get(AgentRun, run_id)
    if run is None:
        return
    run.status = RunStatus.FAILED
    run.error = message[:2000]
    run.finished_at = utcnow()
    db.commit()


@celery_app.task(name="jobhunter.full_search", bind=True, max_retries=0)
def full_search_task(self, run_id: str, user_id: str, config_id: str) -> dict:
    db = SessionLocal()
    try:
        user = db.get(User, uuid.UUID(user_id))
        run = db.get(AgentRun, uuid.UUID(run_id))
        config = db.get(SearchConfig, uuid.UUID(config_id))
        if user is None or run is None or config is None:
            _fail(db, uuid.UUID(run_id), "Utilisateur, run ou profil de recherche introuvable.")
            return {"ok": False}
        asyncio.run(run_service.execute_full_search(db, user=user, config=config, run=run))
        return {"ok": True, "run_id": run_id, "status": run.status.value}
    finally:
        db.close()


@celery_app.task(name="jobhunter.cv_analysis", bind=True, max_retries=0)
def cv_analysis_task(self, run_id: str, user_id: str, profile_id: str) -> dict:
    db = SessionLocal()
    try:
        user = db.get(User, uuid.UUID(user_id))
        run = db.get(AgentRun, uuid.UUID(run_id))
        profile = db.get(Profile, uuid.UUID(profile_id))
        if user is None or run is None or profile is None or not profile.original_cv_path:
            _fail(db, uuid.UUID(run_id), "CV original introuvable.")
            return {"ok": False}

        path = resolve_storage_path(profile.original_cv_path)
        fmt = "pdf" if path.suffix.lower() == ".pdf" else "docx"
        text = extract_text(path, fmt)
        run.status = RunStatus.RUNNING
        db.commit()
        asyncio.run(
            run_service.execute_cv_analysis(
                db,
                user=user,
                cv_text=text,
                filename=profile.original_cv_filename or path.name,
            )
        )
        run = db.get(AgentRun, uuid.UUID(run_id))
        if run is not None:
            run.status = RunStatus.SUCCEEDED
            run.finished_at = utcnow()
            db.commit()
        return {"ok": True, "run_id": run_id}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Tâche CV en échec")
        _fail(db, uuid.UUID(run_id), str(exc))
        return {"ok": False, "error": str(exc)[:500]}
    finally:
        db.close()
