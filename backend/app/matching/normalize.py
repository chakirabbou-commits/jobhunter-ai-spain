"""Normalisation des offres brutes vers le schéma interne."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.matching import taxonomy
from app.schemas.agents import JobLanguage, NormalizedJob


def parse_salary(text: str | None) -> tuple[float | None, float | None]:
    """Extrait une fourchette de salaire depuis un texte libre.

    Exemples : "30.000 - 40.000 € brut/an", "35k€", "2.500 €/mois".
    """
    if not text:
        return None, None
    norm = text.replace("\u00a0", " ").lower()
    monthly = bool(re.search(r"/\s*mois|/mes|mensual|al mes|per month", norm))
    numbers = re.findall(r"\d[\d\.\s]{1,12}(?:,\d+)?", norm)
    values: list[float] = []
    for raw in numbers:
        cleaned = raw.replace(" ", "").replace(".", "").replace(",", ".")
        try:
            value = float(cleaned)
        except ValueError:
            continue
        if "k" in norm and value < 1000:
            value *= 1000
        if monthly:
            value *= 12
        if 5_000 <= value <= 500_000:
            values.append(value)
    if not values:
        return None, None
    return min(values), max(values)


def guess_city(text: str | None, allowed: list[str] | None = None) -> str | None:
    if not text:
        return None
    norm = taxonomy.normalize_text(text)
    candidates = allowed or list(
        {
            "madrid", "barcelona", "valencia", "malaga", "sevilla", "zaragoza",
            "bilbao", "murcia", "alicante", "valladolid", "granada", "palma",
        }
    )
    for city in candidates:
        if taxonomy.normalize_text(city) in norm:
            return city
    return None


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def build_normalized_job(
    *,
    source: str,
    source_url: str,
    title: str,
    company_name: str,
    description: str,
    city: str | None = None,
    published_at: date | None = None,
    salary_min: float | None = None,
    salary_max: float | None = None,
    contract_type: str | None = None,
    remote_type: str | None = None,
    external_id: str | None = None,
    sector: str | None = None,
) -> NormalizedJob:
    """Construit une offre normalisée en enrichissant par heuristiques.

    Les champs fournis explicitement ont priorité sur la détection.
    """
    text = f"{title}\n{description}"
    french_required, french_desired = taxonomy.french_requirement_level(text)

    parsed_min, parsed_max = parse_salary(description)
    if salary_min is None:
        salary_min = parsed_min
    if salary_max is None:
        salary_max = parsed_max

    detected_languages = taxonomy.extract_languages(text)
    languages = [
        JobLanguage(
            language=lang,
            level=None,
            required=(lang == "fr" and french_required),
        )
        for lang in detected_languages
    ]

    return NormalizedJob(
        external_id=external_id,
        source=source,
        source_url=source_url,
        title=title.strip(),
        company_name=company_name.strip(),
        city=city or guess_city(description),
        published_at=published_at or date.today(),
        description=description.strip(),
        skills=taxonomy.extract_skills(text),
        software=taxonomy.extract_software(text),
        languages=languages,
        experience_years_min=_extract_min_years(description),
        seniority=taxonomy.detect_seniority(title) or taxonomy.detect_seniority(description),
        salary_min=salary_min,
        salary_max=salary_max,
        contract_type=contract_type or taxonomy.detect_contract(description),
        remote_type=(remote_type or taxonomy.detect_remote(description)),  # type: ignore[arg-type]
        sector=sector or (taxonomy.extract_sectors(text) or [None])[0],
        french_required=french_required,
        french_desired=french_desired,
        language_of_posting=taxonomy.detect_language_of_posting(description),
    )


def _extract_min_years(text: str) -> float | None:
    norm = taxonomy.normalize_text(text)
    patterns = [
        r"(\d+(?:[.,]\d+)?)\s*(?:\+)?\s*(?:ans|anos|years)\s*(?:minimum|minimo|min)?",
        r"(?:minimum|minimo|at least|au moins)\s*(\d+(?:[.,]\d+)?)\s*(?:ans|anos|years)",
        r"(\d+)\s*-\s*\d+\s*(?:ans|anos|years)",
    ]
    for pattern in patterns:
        match = re.search(pattern, norm)
        if match:
            try:
                return float(match.group(1).replace(",", "."))
            except ValueError:
                continue
    return None
