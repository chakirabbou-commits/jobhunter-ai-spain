"""Collecte réelle depuis des sources publiques autorisées.

Exemple :
    python scripts/fetch_jobs.py --email demo@jobhunter.local
    python scripts/fetch_jobs.py --email demo@jobhunter.local --clean-examples

Ce script :
1. configure les critères avec des boards ATS publics vérifiés + flux RSS ;
2. lance une recherche complète (mode mock => scoring déterministe, coût nul) ;
3. affiche les offres réellement récupérées, avec leurs URLs ;
4. avec --clean-examples, supprime les offres de démonstration example.es.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:  # console Windows : évite les crashs sur → ou accents
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from sqlalchemy import delete, select

from app.db.models import Document, Job, JobMatch, User
from app.db.session import SessionLocal, init_db
from app.ingestion.real_sources import default_real_sources
from app.services import criteria_service, run_service


async def fetch(email: str, clean_examples: bool, reset_jobs: bool) -> None:
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            raise SystemExit(f"Utilisateur introuvable : {email}")

        config = criteria_service.get_or_create_default(db, user)
        criteria = criteria_service.get_current_criteria(db, config)
        sources = default_real_sources()
        updated = criteria.model_copy(update={"sources": sources})
        criteria_service.update_criteria(
            db,
            config=config,
            criteria=updated,
            user_id=user.id,
            reason=f"Sources réelles ({len(sources)} boards ATS/RSS)",
        )
        db.commit()
        print(f"Critères mis à jour : {len(sources)} sources publiques autorisées.")

        if reset_jobs:
            db.execute(delete(Document).where(Document.job_id.is_not(None)))
            db.execute(delete(JobMatch))
            db.execute(delete(Job))
            db.commit()
            print("Offres, matchs et documents générés supprimés (reset complet).")
        elif clean_examples:
            result = db.execute(delete(Job).where(Job.source_url.like("%example.%")));
            db.commit()
            print(f"Offres de démonstration supprimées : {result.rowcount}")

        print("Collecte en cours (réseau réel)…")
        run = await run_service.execute_full_search(db, user=user, config=config)
        print(f"\nStatut : {run.status.value}")
        if run.error:
            print(f"Erreur : {run.error}")
        summary = run.output_summary or {}
        print(
            f"Collectées : {summary.get('jobs_collected', 0)} · "
            f"acceptées : {summary.get('jobs_accepted', 0)} · "
            f"matchs : {summary.get('matches', 0)} · "
            f"documents : {summary.get('documents', 0)}"
        )
        for error in summary.get("collection_errors", []):
            print(f"  ! {error}")
        if summary.get("jobs_collected", 0) == 0:
            print(
                "  Aucune offre collectée. Vérifiez l'accès réseau/DNS ou les tokens de boards."
            )

        rows = db.execute(
            select(Job.company_name_raw, Job.title, Job.city, Job.source, Job.source_url)
            .order_by(Job.first_seen_at.desc())
            .limit(25)
        ).all()
        print("\nOffres en base (les plus récentes) :")
        for company, title, city, source, url in rows:
            print(f"  [{source}] {title} — {company} ({city or 'n/a'})")
            print(f"        {url}")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collecte réelle depuis sources autorisées.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--clean-examples", action="store_true")
    parser.add_argument("--reset-jobs", action="store_true")
    args = parser.parse_args()

    init_db()
    asyncio.run(fetch(args.email, args.clean_examples, args.reset_jobs))


if __name__ == "__main__":
    main()