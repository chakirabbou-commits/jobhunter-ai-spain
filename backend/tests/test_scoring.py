"""Tests du moteur de scoring déterministe."""

from __future__ import annotations

from app.matching.scoring import compute_years_experience, score_job
from app.schemas.agents import NormalizedJob
from app.schemas.criteria import SearchCriteria
from app.schemas.profile import StructuredProfile


def _profile(**overrides) -> StructuredProfile:
    base = {
        "full_name": "Camille Dupont",
        "headline": "Comptable senior",
        "summary": "Comptabilité générale, clôture mensuelle et reporting IFRS en Espagne.",
        "years_experience_total": 8.0,
        "experiences": [
            {
                "company": "Groupe Iberia",
                "title": "Financial Accountant",
                "city": "Madrid",
                "country": "ES",
                "start": "2018-01",
                "end": None,
                "is_current": True,
                "sector": "accounting",
                "missions": ["Clôture mensuelle", "Comptes fournisseurs"],
                "achievements": [],
            }
        ],
        "skills": {
            "accounting": ["general ledger", "accounts payable", "month end close"],
            "finance": ["budgeting", "forecasting"],
            "audit_tax": ["vat"],
            "reporting": ["financial reporting"],
            "other": [],
        },
        "software": [
            {"name": "SAP", "level": "advanced"},
            {"name": "Excel", "level": "expert"},
        ],
        "languages": [
            {"language": "fr", "level": "C1", "level_source": "stated"},
            {"language": "es", "level": "B2", "level_source": "stated"},
            {"language": "en", "level": "B2", "level_source": "stated"},
        ],
    }
    base.update(overrides)
    return StructuredProfile.model_validate(base)


def _job(**overrides) -> NormalizedJob:
    base = {
        "source": "greenhouse",
        "source_url": "https://example.com/jobs/1",
        "title": "Financial Accountant",
        "company_name": "Groupe Iberia",
        "city": "Madrid",
        "country": "ES",
        "description": "Comptabilité générale, SAP, Excel, clôture mensuelle. Français exigé.",
        "skills": ["general ledger", "accounts payable", "month end close"],
        "software": ["SAP", "Excel"],
        "languages": [{"language": "fr", "level": "B2", "required": True}],
        "experience_years_min": 5.0,
        "seniority": "senior",
        "sector": "accounting",
        "french_required": True,
        "language_of_posting": "fr",
    }
    base.update(overrides)
    return NormalizedJob.model_validate(base)


def test_score_in_range_and_reproducible() -> None:
    profile, job, criteria = _profile(), _job(), SearchCriteria()
    first = score_job(profile, job, criteria)
    second = score_job(profile, job, criteria)

    assert first == second
    assert 0 <= first["score"] <= 100
    assert set(first["subscores"]) == {
        "experience",
        "skills",
        "languages",
        "software",
        "seniority",
        "sector",
    }
    assert first["recommendation"] in {"strong_apply", "apply", "consider", "skip"}


def test_strong_profile_scores_high() -> None:
    result = score_job(_profile(), _job(), SearchCriteria())
    assert result["score"] >= 85
    assert result["recommendation"] == "strong_apply"
    assert result["subscores"]["languages"] == 100
    assert result["subscores"]["skills"] == 100


def test_missing_french_penalises_language_score() -> None:
    no_french = _profile(languages=[{"language": "es", "level": "B2"}])
    result = score_job(no_french, _job(), SearchCriteria())
    assert result["subscores"]["languages"] == 0
    assert any("français" in flag for flag in result["language_flags"])


def test_custom_weights_change_total() -> None:
    profile, job, criteria = _profile(), _job(), SearchCriteria()
    default = score_job(profile, job, criteria)
    skills_only = score_job(
        profile,
        job,
        criteria,
        weights={"experience": 0, "skills": 100, "languages": 0, "software": 0, "seniority": 0, "sector": 0},
    )
    assert skills_only["score"] == skills_only["subscores"]["skills"]
    assert skills_only["weights_snapshot"]["skills"] == 100
    assert default["weights_snapshot"]["experience"] == 25.0


def test_compute_years_experience_prefers_stated_total() -> None:
    assert compute_years_experience(_profile()) == 8.0

    computed = compute_years_experience(
        _profile(
            years_experience_total=0.0,
            experiences=[
                {
                    "company": "A",
                    "title": "Comptable",
                    "start": "2020-01",
                    "end": "2022-01",
                }
            ],
        )
    )
    assert computed == 2.0


def test_unknown_sector_gets_neutral_score() -> None:
    result = score_job(_profile(), _job(sector=None), SearchCriteria())
    assert result["subscores"]["sector"] == 65.0