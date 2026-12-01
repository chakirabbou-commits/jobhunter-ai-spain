"""Formatage localisé des périodes d'expérience (FR / ES / EN)."""

from __future__ import annotations

import re

MONTHS = {
    "fr": [
        "Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
        "Août", "Septembre", "Octobre", "Novembre", "Décembre",
    ],
    "es": [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
        "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
    ],
    "en": [
        "January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December",
    ],
}

PRESENT = {"fr": "Aujourd'hui", "es": "Actualidad", "en": "Present"}

COUNTRY_NAMES = {
    "DZ": {"fr": "Algérie", "es": "Argelia", "en": "Algeria"},
    "ES": {"fr": "Espagne", "es": "España", "en": "Spain"},
    "FR": {"fr": "France", "es": "Francia", "en": "France"},
    "MA": {"fr": "Maroc", "es": "Marruecos", "en": "Morocco"},
    "PT": {"fr": "Portugal", "es": "Portugal", "en": "Portugal"},
    "BE": {"fr": "Belgique", "es": "Bélgica", "en": "Belgium"},
    "CH": {"fr": "Suisse", "es": "Suiza", "en": "Switzerland"},
    "LU": {"fr": "Luxembourg", "es": "Luxemburgo", "en": "Luxembourg"},
    "DE": {"fr": "Allemagne", "es": "Alemania", "en": "Germany"},
    "NL": {"fr": "Pays-Bas", "es": "Países Bajos", "en": "Netherlands"},
    "IT": {"fr": "Italie", "es": "Italia", "en": "Italy"},
    "GB": {"fr": "Royaume-Uni", "es": "Reino Unido", "en": "United Kingdom"},
    "TN": {"fr": "Tunisie", "es": "Túnez", "en": "Tunisia"},
}

_DATE_RE = re.compile(r"((?:19|20)\d{2})(?:[-/](\d{1,2}))?|(\d{1,2})[-/]((?:19|20)\d{2})")
_CURRENT_RE = re.compile(
    r"présent|present|actualidad|now|en cours|aujourd'?hui|actuel", re.I
)


def _format_date(year: str, month: str | None, language: str) -> str:
    if not month:
        return year
    try:
        index = max(1, min(12, int(month)))
    except ValueError:
        return year
    month_name = MONTHS.get(language, MONTHS["fr"])[index - 1]
    return f"{month_name} {year}"


def format_period(period: str | None, language: str = "fr") -> str:
    """Transforme `2024-06 – 2025-03` en `Juin 2024 - Mars 2025`."""
    if not period:
        return ""
    language = language if language in MONTHS else "fr"
    text = str(period).replace("–", "-").replace("—", "-")
    matches = _DATE_RE.findall(text)
    dates: list[str] = []
    for year_a, month_a, month_b, year_b in matches:
        if year_a:
            dates.append(_format_date(year_a, month_a or None, language))
        elif year_b:
            dates.append(_format_date(year_b, month_b or None, language))

    if not dates:
        return str(period)

    residual = re.sub(r"[\s\-–—/]+", "", _DATE_RE.sub("", text))
    if residual and not _CURRENT_RE.search(text):
        return str(period)

    start = dates[0]
    if _CURRENT_RE.search(text):
        end = PRESENT[language]
    elif len(dates) > 1:
        end = dates[1]
    else:
        return start
    return f"{start} - {end}"


def format_location(city: str | None, country: str | None, language: str = "fr") -> str:
    parts: list[str] = []
    if city:
        parts.append(str(city).strip())
    if country:
        key = str(country).strip().upper()
        parts.append(COUNTRY_NAMES.get(key, {}).get(language, str(country).strip()))
    return " ".join(part for part in parts if part)