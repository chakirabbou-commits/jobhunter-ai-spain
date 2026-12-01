"""Tests de la lettre de motivation déterministe (repli)."""

from __future__ import annotations

from app.llm.mock import _mock_cover_letter


def test_mock_letter_accepts_company_object_and_has_body() -> None:
    result = _mock_cover_letter(
        {
            "profile": {
                "years_experience_total": 11,
                "skills": {"accounting": ["general ledger"]},
                "languages": [{"language": "fr", "level": "C1"}],
            },
            "job": {"title": "Manager Business Audit", "company_name": "N26"},
            "company": {"name": "N26"},
            "language": "fr",
        }
    )
    assert result["body"]
    assert "{'name'" not in result["body"]
    assert "N26" in result["body"]


def test_mock_letter_in_three_languages() -> None:
    for language in ("fr", "es", "en"):
        result = _mock_cover_letter(
            {
                "profile": {"years_experience_total": 11, "languages": [{"language": "fr", "level": "C1"}]},
                "job": {"title": "Financial Accountant", "company_name": "Acme"},
                "company": "Acme",
                "language": language,
            }
        )
        assert result["language"] == language
        assert len(result["body"]) > 80