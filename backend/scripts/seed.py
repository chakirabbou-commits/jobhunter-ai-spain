"""Seed de démonstration — utilisateur, profil, critères et deux offres.

Usage :
    python scripts/seed.py
    python scripts/seed.py --email demo@exemple.es --password 'MotDePasse123!'
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import User
from app.db.session import SessionLocal, init_db
from app.ingestion.real_sources import default_real_sources
from app.schemas.profile import StructuredProfile
from app.services import criteria_service, profile_service

PROFILE = StructuredProfile.model_validate(
    {
        "full_name": "Camille Dupont",
        "headline": "Comptable senior — finance international",
        "summary": (
            "8 ans d'expérience en comptabilité générale et clôture mensuelle, "
            "environnement hispanophone et reporting IFRS."
        ),
        "years_experience_total": 8.0,
        "experiences": [
            {
                "company": "Groupe Iberia",
                "title": "Financial Accountant",
                "city": "Madrid",
                "country": "ES",
                "start": "2019-03",
                "end": None,
                "is_current": True,
                "sector": "accounting",
                "missions": [
                    "Clôture mensuelle et consolidation",
                    "Comptes fournisseurs et rapprochements bancaires",
                ],
                "achievements": ["Réduction du délai de clôture de 5 à 3 jours"],
            },
            {
                "company": "Cabinet Audit Sur",
                "title": "Assistant comptable",
                "city": "Barcelona",
                "country": "ES",
                "start": "2016-09",
                "end": "2019-02",
                "is_current": False,
                "sector": "audit",
                "missions": ["TVA", "Déclarations fiscales", "Audit externe"],
                "achievements": [],
            },
        ],
        "education": [
            {"degree": "Master Comptabilité Contrôle Audit", "institution": "Université de Madrid", "year": 2016}
        ],
        "skills": {
            "accounting": ["general ledger", "accounts payable", "month end close", "bank reconciliation"],
            "finance": ["budgeting", "forecasting", "variance analysis"],
            "audit_tax": ["vat", "ifrs"],
            "reporting": ["financial reporting"],
            "other": [],
        },
        "software": [
            {"name": "SAP", "level": "advanced"},
            {"name": "Excel", "level": "expert"},
            {"name": "Power BI", "level": "intermediate"},
        ],
        "languages": [
            {"language": "fr", "level": "native", "level_source": "stated"},
            {"language": "es", "level": "C1", "level_source": "stated"},
            {"language": "en", "level": "B2", "level_source": "stated"},
        ],
        "certifications": [],
        "strengths": ["Clôture mensuelle", "Environnement international"],
        "gaps": ["Consolidation multipays à approfondir"],
        "suggested_titles": ["Financial Accountant", "Contrôleur de gestion"],
        "contact": {"email": "camille.dupont@example.es", "city": "Madrid", "country": "ES"},
        "warnings": [],
    }
)

def main() -> None:
    parser = argparse.ArgumentParser(description="Crée un jeu de données de démonstration.")
    parser.add_argument("--email", default="demo@jobhunter.local")
    parser.add_argument("--password", default="DemoPassword123!")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == args.email.lower()))
        if user is None:
            user = User(
                email=args.email.lower(),
                password_hash=hash_password(args.password),
                full_name="Camille Dupont",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"Utilisateur créé : {user.email}")
        else:
            print(f"Utilisateur existant : {user.email}")

        profile = profile_service.upsert_from_structured(db, user=user, structured=PROFILE)
        profile_service.validate(db, profile)
        db.commit()
        print(f"Profil prêt (v{profile.version}, validé).")

        config = criteria_service.get_or_create_default(db, user)
        criteria = criteria_service.get_current_criteria(db, config)
        sources = default_real_sources()
        criteria_service.update_criteria(
            db,
            config=config,
            criteria=criteria.model_copy(update={"sources": sources}),
            user_id=user.id,
            reason=f"Sources réelles ({len(sources)} boards ATS/RSS)",
        )
        db.commit()
        print(
            f"Profil de recherche : {config.name} (v{config.current_version}) — "
            f"{len(sources)} sources publiques autorisées"
        )
        print("Aucune offre fictive importée. Pour collecter de vraies offres :")
        print(f"  python scripts/fetch_jobs.py --email {args.email}")

        print("\nConnexion :")
        print(f"  email    : {args.email}")
        print(f"  password : {args.password}")
    finally:
        db.close()


if __name__ == "__main__":
    main()