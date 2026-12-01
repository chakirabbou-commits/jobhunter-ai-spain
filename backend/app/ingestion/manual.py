"""Import manuel / capture assistée.

L'utilisateur colle une offre (URL + texte) depuis une plateforme fermée.
C'est le mécanisme légal qui remplace le scraping interdit.
"""

from __future__ import annotations

from typing import Any

from app.ingestion.base import SourceInfo
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob


class ManualSource:
    info = SourceInfo(
        key="manual",
        label="Import manuel / capture assistée",
        access="manual",
        notes="L'utilisateur colle l'offre ; aucune automatisation de plateforme fermée.",
    )

    def import_one(self, data: dict[str, Any]) -> NormalizedJob:
        return build_normalized_job(
            source=str(data.get("source") or "manual"),
            source_url=str(data["source_url"]),
            title=str(data["title"]),
            company_name=str(data["company_name"]),
            description=str(data["description"]),
            city=data.get("city"),
            published_at=data.get("published_at"),
            salary_min=data.get("salary_min"),
            salary_max=data.get("salary_max"),
            contract_type=data.get("contract_type"),
            remote_type=data.get("remote_type"),
        )
