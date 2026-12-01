"""Réanalyse les CV déjà importés avec l'extraction courante.

Utile après une amélioration du CV ANALYST : les profils dont les expériences
ou les formations n'ont pas été extraites sont recalculés depuis le fichier
original conservé (aucune invention : on relit le même CV).

Usage :
    python scripts/repair_profiles.py
    python scripts/repair_profiles.py --all      # réanalyse même les profils complets
    python scripts/repair_profiles.py --email demo@jobhunter.local
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.models import Profile, User
from app.db.session import SessionLocal, init_db
from app.documents.parse import extract_text
from app.documents.storage import resolve_storage_path
from app.services import run_service


async def repair(email: str | None, force: bool) -> None:
    db = SessionLocal()
    try:
        stmt = select(Profile).where(Profile.original_cv_path.is_not(None))
        if email:
            user = db.scalar(select(User).where(User.email == email.lower()))
            if user is None:
                raise SystemExit(f"Utilisateur introuvable : {email}")
            stmt = stmt.where(Profile.user_id == user.id)

        profiles = list(db.scalars(stmt))
        if not profiles:
            print("Aucun profil avec CV original à réanalyser.")
            return

        repaired = 0
        for profile in profiles:
            has_experiences = bool(profile.experiences)
            has_education = bool(profile.education)
            if has_experiences and has_education and not force:
                print(f"- profil {profile.id} : déjà complet, ignoré")
                continue

            path = resolve_storage_path(profile.original_cv_path)
            if not path.exists():
                print(f"- profil {profile.id} : fichier absent ({profile.original_cv_path}), ignoré")
                continue

            user = db.get(User, profile.user_id)
            if user is None:
                print(f"- profil {profile.id} : utilisateur absent, ignoré")
                continue

            fmt = "pdf" if path.suffix.lower() == ".pdf" else "docx"
            text = extract_text(path, fmt)
            _, structured, _ = await run_service.execute_cv_analysis(
                db,
                user=user,
                cv_text=text,
                filename=profile.original_cv_filename or path.name,
            )
            repaired += 1
            print(
                f"- profil {profile.id} ({user.email}) : "
                f"{len(structured.experiences)} expérience(s), {len(structured.education)} formation(s)"
            )

        print(f"\n{repaired} profil(s) réanalysé(s).")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Réanalyse des CV importés.")
    parser.add_argument("--email", default=None)
    parser.add_argument("--all", action="store_true", help="Forcer la réanalyse de tous les profils")
    args = parser.parse_args()

    init_db()
    asyncio.run(repair(args.email, args.all))


if __name__ == "__main__":
    main()