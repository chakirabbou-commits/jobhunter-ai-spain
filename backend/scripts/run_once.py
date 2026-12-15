"""Exécute un run de recherche dans un processus séparé.

Le run (collecte réseau + scoring + génération) est lourd. L'exécuter dans le
processus de l'API bloquait la boucle d'événements (toutes les requêtes
expiraient). On le lance donc dans un processus dédié : l'API reste réactive.

Appelé par `app/api/v1/runs.py` :
    python scripts/run_once.py <run_id>
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.db.models import AgentRun, RunStatus, SearchConfig, User  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import run_service  # noqa: E402


async def _run(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.get(AgentRun, uuid.UUID(run_id))
        if run is None or run.workflow != "full_search":
            return
        user = db.get(User, run.user_id)
        config = db.get(SearchConfig, run.search_config_id) if run.search_config_id else None
        if user is None or config is None:
            run.status = RunStatus.FAILED
            run.error = "Utilisateur ou configuration de recherche introuvable."
            db.commit()
            return
        await run_service.execute_full_search(db, user=user, config=config, run=run)
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python scripts/run_once.py <run_id>")
    asyncio.run(_run(sys.argv[1]))