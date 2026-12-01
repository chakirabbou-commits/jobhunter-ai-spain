"""Supprime les preuves et données de démonstration (URL example.*).

Usage :
    python scripts/clean_placeholders.py
    python scripts/clean_placeholders.py --dry-run --delete-demo-companies

Actions :
1. supprime les preuves (CompanyEvidence) dont l'URL est un domaine de démo ;
2. rétrograde les entreprises qui n'ont plus aucune preuve réelle ;
3. avec --delete-demo-companies, supprime les entreprises de démo devenues vides.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:  # console Windows : évite les crashs sur → ou accents
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

from sqlalchemy import func, select

from app.core.urls import is_placeholder_url
from app.db.models import Company, CompanyEvidence, EvidenceStatus, Job
from app.db.session import SessionLocal, init_db

DEMO_COMPANY_NAMES = {"Iberia Solutions SL", "Catalonia Finance SA"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Nettoie les données de démonstration.")
    parser.add_argument("--dry-run", action="store_true", help="Affiche sans modifier.")
    parser.add_argument(
        "--delete-demo-companies",
        action="store_true",
        help="Supprime aussi les entreprises de démo devenues vides.",
    )
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        evidence_rows = list(db.scalars(select(CompanyEvidence)).all())
        placeholders = [ev for ev in evidence_rows if is_placeholder_url(ev.source_url)]
        print(f"Preuves de démonstration trouvées : {len(placeholders)}")

        real_evidence_count: dict = defaultdict(int)
        for ev in evidence_rows:
            if not is_placeholder_url(ev.source_url):
                real_evidence_count[ev.company_id] += 1

        affected_ids = {ev.company_id for ev in placeholders}
        for ev in placeholders:
            print(f"  - suppression preuve {ev.id} ({ev.source_url})")
            if not args.dry_run:
                db.delete(ev)

        if not args.dry_run:
            db.flush()

        print("\nEntreprises rétrogradées (plus aucune preuve réelle) :")
        for company_id in affected_ids:
            if real_evidence_count.get(company_id):
                continue
            company = db.get(Company, company_id)
            if company is None:
                continue
            print(f"  - {company.name} : statut → unverified, confiance réduite")
            if not args.dry_run:
                company.status = EvidenceStatus.UNVERIFIED
                company.confidence = min(company.confidence, 30)
                company.french_speaking_flag = False
                company.last_verified_at = None

        if args.delete_demo_companies:
            print("\nEntreprises de démo vides supprimées :")
            for company in db.scalars(select(Company)).all():
                if company.name not in DEMO_COMPANY_NAMES:
                    continue
                if real_evidence_count.get(company.id):
                    continue
                job_count = db.scalar(
                    select(func.count(Job.id)).where(Job.company_id == company.id)
                )
                if job_count == 0:
                    print(f"  - {company.name}")
                    if not args.dry_run:
                        db.delete(company)

        if args.dry_run:
            db.rollback()
            print("\n(dry-run : aucune modification enregistrée)")
        else:
            db.commit()
            print("\nNettoyage terminé.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
