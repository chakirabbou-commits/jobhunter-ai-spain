"""Déduplication des offres.

Deux niveaux :
1. `description_hash` : contenu identique (repost sur une autre source) ;
2. clé métier `(entreprise normalisée, intitulé normalisé, ville)`.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from app.matching.taxonomy import normalize_text

LEGAL_SUFFIXES = (
    "s.a.", "sa", "s.l.", "sl", "s.l.u.", "slu", "sas", "sarl", "sociedad limitada",
    "sociedad anonima", "gmbh", "inc", "ltd", "llc", "bv", "nv", "group", "grupo",
)


def strip_legal_suffix(name: str) -> str:
    norm = normalize_text(name)
    changed = True
    while changed:
        changed = False
        for suffix in LEGAL_SUFFIXES:
            if norm.endswith(" " + suffix):
                norm = norm[: -(len(suffix) + 1)].strip()
                changed = True
    return norm


def description_hash(description: str) -> str:
    norm = re.sub(r"[^a-z0-9 ]", " ", normalize_text(description))
    norm = re.sub(r"\s+", " ", norm).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def dedupe_key(company: str, title: str, city: str | None) -> str:
    parts = [strip_legal_suffix(company), normalize_text(title), normalize_text(city or "")]
    return "|".join(parts)


def _job_field(job: Any, field: str) -> Any:
    if isinstance(job, dict):
        return job.get(field)
    return getattr(job, field, None)


def split_duplicates(jobs: list[Any]) -> tuple[list[Any], list[dict]]:
    """Retourne (offres uniques, liste des doublons avec leur raison)."""
    unique: list[Any] = []
    duplicates: list[dict] = []
    seen_hashes: dict[str, Any] = {}
    seen_keys: dict[str, Any] = {}

    for job in jobs:
        description = _job_field(job, "description") or ""
        company = _job_field(job, "company_name") or _job_field(job, "company_name_raw") or ""
        title = _job_field(job, "title") or ""
        city = _job_field(job, "city")
        url = _job_field(job, "source_url")

        h = description_hash(description)
        key = dedupe_key(company, title, city)

        if h in seen_hashes:
            duplicates.append(
                {"source_url": url, "reason": "description identique", "duplicate_of": _job_field(seen_hashes[h], "source_url")}
            )
            continue
        if key in seen_keys:
            duplicates.append(
                {"source_url": url, "reason": "même entreprise / intitulé / ville", "duplicate_of": _job_field(seen_keys[key], "source_url")}
            )
            continue

        seen_hashes[h] = job
        seen_keys[key] = job
        unique.append(job)

    return unique, duplicates
