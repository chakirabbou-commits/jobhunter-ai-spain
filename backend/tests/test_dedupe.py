"""Tests de déduplication des offres."""

from __future__ import annotations

from app.matching.dedupe import (
    dedupe_key,
    description_hash,
    split_duplicates,
    strip_legal_suffix,
)


def _job(**overrides) -> dict:
    base = {
        "company_name": "Groupe Iberia S.L.",
        "title": "Financial Accountant",
        "city": "Madrid",
        "description": "Comptabilité générale et clôture mensuelle.",
        "source_url": "https://example.com/a",
    }
    base.update(overrides)
    return base


def test_strip_legal_suffix() -> None:
    assert strip_legal_suffix("Groupe Iberia S.L.") == "groupe iberia"
    assert strip_legal_suffix("ACME SA") == "acme"
    assert strip_legal_suffix("Société Générale") == "societe generale"


def test_description_hash_is_stable_and_normalized() -> None:
    first = description_hash("Comptabilité générale, clôture mensuelle !")
    second = description_hash("comptabilite generale  cloture mensuelle")
    third = description_hash("Autre contenu")
    assert first == second
    assert first != third


def test_dedupe_key_ignores_legal_suffix_and_case() -> None:
    assert dedupe_key("Groupe Iberia S.L.", "Financial Accountant", "Madrid") == dedupe_key(
        "GROUPE IBERIA", "financial accountant", "madrid"
    )


def test_split_duplicates_removes_same_description() -> None:
    unique, duplicates = split_duplicates(
        [
            _job(source_url="https://example.com/a"),
            _job(source_url="https://example.com/b"),
        ]
    )
    assert len(unique) == 1
    assert len(duplicates) == 1
    assert duplicates[0]["reason"] == "description identique"
    assert duplicates[0]["duplicate_of"] == "https://example.com/a"


def test_split_duplicates_removes_same_company_title_city() -> None:
    unique, duplicates = split_duplicates(
        [
            _job(source_url="https://example.com/a"),
            _job(source_url="https://example.com/b", description="Une autre description très différente."),
        ]
    )
    assert len(unique) == 1
    assert duplicates[0]["reason"] == "même entreprise / intitulé / ville"


def test_distinct_jobs_are_kept() -> None:
    unique, duplicates = split_duplicates(
        [
            _job(source_url="https://example.com/a"),
            _job(
                source_url="https://example.com/b",
                company_name="Autre Société",
                title="Contrôleur de gestion",
                city="Barcelona",
                description="Contrôle de gestion et budgeting.",
            ),
        ]
    )
    assert len(unique) == 2
    assert duplicates == []