"""Tolérance des schémas face aux variantes de sortie LLM."""

from __future__ import annotations

from app.schemas.agents import MatchJustification


def test_match_justification_coerces_object_lists_and_free_recommendation() -> None:
    result = MatchJustification.model_validate(
        {
            "score_flags": [
                {"code": "skills", "reason": "Compétences vérifiées dans le texte."},
                {"champ": "software", "description": "SAP absent du profil."},
            ],
            "rationale": {"summary": "Profil partiellement aligné.", "detail": "Écart sectoriel."},
            "matched_skills": [{"skill": "SAP"}, {"skill": "Excel"}],
            "missing_skills": [{"skill": "Power BI"}],
            "strengths": [{"text": "Expérience solide"}],
            "weaknesses": ["Anglais non prouvé"],
            "recommendation": "ne pas postuler",
        }
    )

    assert result.score_flags == [
        "Compétences vérifiées dans le texte.",
        "SAP absent du profil.",
    ]
    assert result.rationale == "Profil partiellement aligné. Écart sectoriel."
    assert result.matched_skills == ["SAP", "Excel"]
    assert result.missing_skills == ["Power BI"]
    assert result.strengths == ["Expérience solide"]
    assert result.recommendation == "skip"


def test_match_justification_normalizes_common_recommendations() -> None:
    assert (
        MatchJustification.model_validate({"recommendation": "fortement recommandé"}).recommendation
        == "strong_apply"
    )
    assert (
        MatchJustification.model_validate({"recommendation": "à envisager"}).recommendation
        == "consider"
    )
    assert (
        MatchJustification.model_validate({"recommendation": "postuler"}).recommendation
        == "apply"
    )