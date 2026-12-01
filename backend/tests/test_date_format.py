"""Tests du formatage localisé des dates et lieux."""

from __future__ import annotations

from app.documents.date_format import format_location, format_period


def test_period_french_months() -> None:
    assert format_period("2024-06 – 2025-03", "fr") == "Juin 2024 - Mars 2025"
    assert format_period("2018-11 – présent", "fr") == "Novembre 2018 - Aujourd'hui"


def test_period_spanish_and_english() -> None:
    assert format_period("2024-06 – 2025-03", "es") == "Junio 2024 - Marzo 2025"
    assert format_period("2024-06 – 2025-03", "en") == "June 2024 - March 2025"
    assert format_period("2018-11 – present", "en") == "November 2018 - Present"


def test_period_keeps_plain_text() -> None:
    assert format_period("Depuis 2020", "fr") == "Depuis 2020"


def test_location_city_and_country() -> None:
    assert format_location("Alger", "Algérie", "fr") == "Alger Algérie"
    assert format_location("Alger", "DZ", "fr") == "Alger Algérie"
    assert format_location("Alger", "DZ", "en") == "Alger Algeria"
    assert format_location(None, "ES", "es") == "España"