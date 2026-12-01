"""Exécute une recherche complète en ligne de commande (mode mock ou live).

Usage :
    python scripts/run_search.py --email demo@jobhunter.local
    python scripts/run_search.py --email demo@jobhunter.local --config-id <uuid>
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.models import Job, User
from app.db.session import SessionLocal, init_db
from app.services import criteria_service, run_service
from app.services.job_service import job_to_normalized


async def _run(email: str, config_id: str | None, include_imported: bool) -> None:
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            raise SystemExit(f"Utilisateur introuvable : {email}")

        if config_id:
            config = criteria_service.get_config(db, user.id, uuid.UUID(config_id))
        else:
            config = criteria_service.get_or_create_default(db, user)

        print(f"Run pour {user.email} — critères « {config.name} » v{config.current_version}")

        raw_jobs = None
        if include_imported:
            criteria = criteria_service.get_current_criteria(db, config)
            imported = [
                job_to_normalized(job).model_dump(mode="json")
                for job in db.scalars(select(Job))
            ]
            collected = await run_service._collect_jobs(criteria)  # noqa: SLF001
            raw_jobs = imported + collected
            print(f"Offres importées réutilisées : {len(imported)} · sources : {len(collected)}")

        run = await run_service.execute_full_search(
            db, user=user, config=config, raw_jobs=raw_jobs
        )
        print(f"Statut : {run.status.value}")
        if run.error:
            print(f"Erreur : {run.error}")
        print(f"Tokens : {run.tokens_in + run.tokens_out} · coût : {float(run.cost_usd):.6f} USD")
        print("Résumé :")
        for key, value in (run.output_summary or {}).items():
            print(f"  {key}: {value}")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Lance une recherche complète.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--config-id", default=None)
    parser.add_argument(
        "--include-imported",
        action="store_true",
        help="Réutilise les offres déjà importées en base (démo hors ligne).",
    )
    args = parser.parse_args()

    init_db()
    asyncio.run(_run(args.email, args.config_id, args.include_imported))


if __name__ == "__main__":
    main()