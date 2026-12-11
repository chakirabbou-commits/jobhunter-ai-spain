"""Registre des sources et collecte.

Chaque source expose son statut d'accès. Aucune source `assisted` n'est
appelée automatiquement : elle produit une URL à ouvrir manuellement.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from app.ingestion.base import JobSource, SourceQuery
from app.ingestion.adzuna import AdzunaSource
from app.ingestion.aggregators import (
    ArbeitnowSource,
    HimalayasSource,
    JobicySource,
    RemotiveSource,
)
from app.ingestion.francetravail import FranceTravailSource
from app.ingestion.greenhouse import GreenhouseSource
from app.ingestion.lever import LeverSource
from app.ingestion.recruitee import RecruiteeSource
from app.ingestion.rss import RssSource
from app.ingestion.urlbuilder import CATALOG as URL_CATALOG
from app.schemas.agents import NormalizedJob

logger = logging.getLogger(__name__)


@dataclass
class SourceSpec:
    kind: str  # greenhouse | lever | recruitee | rss | francetravail
    identifier: str = ""
    company_name: str | None = None


@dataclass
class CollectionResult:
    jobs: list[NormalizedJob] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def build_source(spec: SourceSpec) -> JobSource | None:
    kind = spec.kind.lower()
    if kind == "greenhouse":
        return GreenhouseSource(spec.identifier, spec.company_name)
    if kind == "lever":
        return LeverSource(spec.identifier, spec.company_name)
    if kind == "recruitee":
        return RecruiteeSource(spec.identifier, spec.company_name)
    if kind == "rss":
        return RssSource(spec.identifier, spec.company_name or "Entreprise (RSS)")
    if kind == "francetravail":
        return FranceTravailSource()
    if kind == "adzuna":
        return AdzunaSource(country=spec.identifier or None, company_name=spec.company_name)
    if kind == "arbeitnow":
        return ArbeitnowSource()
    if kind == "remotive":
        return RemotiveSource()
    if kind == "jobicy":
        return JobicySource()
    if kind == "himalayas":
        return HimalayasSource()
    return None


async def collect(specs: list[SourceSpec], query: SourceQuery) -> CollectionResult:
    """Collecte en parallèle, sans qu'une source en panne bloque les autres."""
    result = CollectionResult()
    sources = [(spec, build_source(spec)) for spec in specs]
    sources = [(spec, src) for spec, src in sources if src is not None]

    async def _run(spec: SourceSpec, source: JobSource) -> None:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                jobs = await source.fetch(query)
                result.jobs.extend(jobs)
                return
            except Exception as exc:  # noqa: BLE001 - on isole chaque source
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(2 * (attempt + 1))
        logger.warning("Source %s (%s) en échec : %s", spec.kind, spec.identifier, last_error)
        result.errors.append(f"{spec.kind}:{spec.identifier} -> {last_error}")

    await asyncio.gather(*(_run(spec, src) for spec, src in sources))
    return result


# --------------------------------------------------------------------------- #
# Catalogue exposé par l'API
# --------------------------------------------------------------------------- #
_AUTOMATED: list[dict[str, Any]] = [
    {"key": "greenhouse", "label": "Greenhouse", "access": "api", "automated": True,
     "category": "ats", "note": "Boards publics, aucune authentification."},
    {"key": "lever", "label": "Lever", "access": "api", "automated": True,
     "category": "ats", "note": "Postings publics."},
    {"key": "recruitee", "label": "Recruitee", "access": "api", "automated": True,
     "category": "ats", "note": "Endpoint /api/offers/ public."},
    {"key": "rss", "label": "Flux RSS", "access": "rss", "automated": True,
     "category": "rss", "note": "Flux publiés volontairement par l'éditeur."},
    {"key": "francetravail", "label": "France Travail", "access": "api", "automated": True,
     "category": "public_api", "note": "API officielle gratuite (clés requises)."},
    {"key": "adzuna", "label": "Adzuna (agrégateur, ETT incluses)", "access": "api", "automated": True,
     "category": "aggregator", "note": "Offres agrégées (dont ETT) ; clés gratuites developer.adzuna.com."},
    {"key": "arbeitnow", "label": "Arbeitnow", "access": "api", "automated": True,
     "category": "aggregator", "note": "API publique sans clé."},
    {"key": "remotive", "label": "Remotive", "access": "api", "automated": True,
     "category": "aggregator", "note": "API publique sans clé (remote)."},
    {"key": "jobicy", "label": "Jobicy", "access": "api", "automated": True,
     "category": "aggregator", "note": "API publique sans clé (remote)."},
    {"key": "himalayas", "label": "Himalayas", "access": "api", "automated": True,
     "category": "aggregator", "note": "API publique sans clé (remote)."},
    {"key": "manual", "label": "Import manuel / assisté", "access": "manual", "automated": False,
     "category": "manual", "note": "Coller une annonce depuis n'importe quelle plateforme."},
]

SOURCE_CATALOG: list[dict[str, Any]] = list(_AUTOMATED) + [
    {
        "key": item["platform"],
        "label": item["label"],
        "access": item["access"],
        "automated": False,
        "category": item["category"],
        "note": item["note"],
    }
    for item in URL_CATALOG
    if item["platform"] not in {entry["key"] for entry in _AUTOMATED}
]

AUTOMATED_KINDS = {entry["key"] for entry in _AUTOMATED if entry["automated"]}
ASSISTED_KINDS = {entry["key"] for entry in SOURCE_CATALOG if not entry["automated"]}
