"""Tests d'extraction de CV (DOCX, PDF) et heuristiques."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from docx import Document

from app.documents.parse import (
    estimate_years_experience,
    extract_contact,
    extract_education,
    extract_experiences,
    extract_heuristics,
    extract_text,
    guess_name,
    split_sections,
)

SAMPLE = """Camille Dupont
camille.dupont@example.com | +34 600 123 456 | linkedin.com/in/camille-dupont

EXPERIENCE
2018 - present
Financial Accountant | Groupe Iberia | Madrid
- Cloture mensuelle et comptes fournisseurs
- SAP, Excel, IFRS

2015 - 2018
Assistant comptable | Cabinet Madrid | Madrid
- TVA et declarations fiscales

FORMATION
Master Comptabilite | Universite de Madrid | 2015

COMPETENCES
Comptabilite generale, comptes fournisseurs, SAP, Excel, Power BI

LANGUES
Francais C1, Espagnol B2, Anglais B2
"""

# CV réaliste avec dates sur leur propre ligne et en-têtes sur plusieurs lignes.
REALISTIC_CV = """Camille Dupont
camille.dupont@example.es | +34 600 123 456

EXPERIENCES PROFESSIONNELLES

Financial Accountant | Groupe Iberia | Madrid
Mars 2019 - present
- Cloture mensuelle et comptes fournisseurs
- SAP, Excel, IFRS

Assistant comptable
Cabinet Audit Sur - Barcelona
09/2016 - 02/2019
- TVA et declarations fiscales

FORMATION
Master Comptabilite Controle Audit | Universite de Madrid | 2016
BTS Comptabilite
Lycee Jean Moulin | 2013

COMPETENCES
Comptabilite generale, comptes fournisseurs, SAP, Excel, IFRS

LANGUES
Francais C1, Espagnol B2, Anglais B2
"""


def test_extract_docx(tmp_path: Path) -> None:
    path = tmp_path / "cv.docx"
    document = Document()
    for line in SAMPLE.splitlines():
        document.add_paragraph(line)
    document.save(path)

    text = extract_text(path)
    assert "Camille Dupont" in text
    assert "Financial Accountant" in text


def test_extract_pdf(tmp_path: Path) -> None:
    path = tmp_path / "cv.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in SAMPLE.splitlines():
        page.insert_text((72, y), line, fontsize=9)
        y += 12
    doc.save(path)
    doc.close()

    text = extract_text(path)
    assert "Camille Dupont" in text
    assert "SAP" in text


def test_contact_and_name_heuristics() -> None:
    contact = extract_contact(SAMPLE)
    assert contact["email"] == "camille.dupont@example.com"
    assert contact["linkedin"] and "linkedin.com/in/camille-dupont" in contact["linkedin"]
    assert contact["phone"] and sum(c.isdigit() for c in contact["phone"]) >= 7
    assert guess_name(SAMPLE) == "Camille Dupont"


def test_estimate_years_from_dates() -> None:
    years = estimate_years_experience(SAMPLE)
    assert years >= 3


def test_estimate_years_prefers_explicit_statement() -> None:
    text = (
        "Senior finance professional with 11+ years of progressive experience in FP&A.\n"
        "EXPERIENCE\n"
        "2010 - 2012\nSales Representative | Sawaben Sarl\n"
        "2012 - 2018\nAccounting Officer | Vincotte International\n"
        "2018 - 2022\nFinance Manager | Alicef Spa\n"
        "2024 - 2025\nHead of Finance | Sarl Miniros\n"
        "2023 - 2024\nSenior Tax Consultant | Grant Thornton Algeria\n"
    )
    assert estimate_years_experience(text) == 11.0


def test_estimate_years_merges_overlapping_ranges() -> None:
    text = (
        "EXPERIENCE\n"
        "2010 - 2012\nRole A | Company A\n"
        "2012 - 2018\nRole B | Company B\n"
        "2018 - 2022\nRole C | Company C\n"
    )
    # Union 2010 → 2022 = 12 ans (et non 14 par simple somme).
    assert estimate_years_experience(text) == 12.0


def test_split_sections() -> None:
    sections = split_sections(SAMPLE)
    assert "Financial Accountant" in sections.get("experience", "")
    assert "Master" in sections.get("education", "")
    assert "SAP" in sections.get("skills", "")


def test_extract_heuristics_marks_inferred_levels() -> None:
    data = extract_heuristics(SAMPLE)
    assert data["full_name"] == "Camille Dupont"
    assert data["contact"]["email"] == "camille.dupont@example.com"
    languages = {item["language"]: item for item in data["languages"]}
    assert "fr" in languages
    assert languages["fr"]["level"] == "C1"
    assert languages["fr"]["level_source"] == "inferred"
    software = {item["name"].lower() for item in data["software"]}
    assert "sap" in software


def test_extract_experiences_realistic_layout() -> None:
    experiences = extract_experiences(REALISTIC_CV)
    assert len(experiences) == 2

    current = experiences[0]
    assert current["title"] == "Financial Accountant"
    assert current["company"] == "Groupe Iberia"
    assert current["start"] == "2019-03"
    assert current["end"] is None
    assert current["is_current"] is True
    assert any("Cloture" in mission for mission in current["missions"])

    previous = experiences[1]
    assert previous["title"] == "Assistant comptable"
    assert previous["company"] == "Cabinet Audit Sur"
    assert previous["start"] == "2016-09"
    assert previous["end"] == "2019-02"
    assert previous["is_current"] is False


def test_extract_education_realistic_layout() -> None:
    education = extract_education(REALISTIC_CV)
    assert len(education) == 2

    assert education[0]["degree"].startswith("Master")
    assert education[0]["institution"] == "Universite de Madrid"
    assert education[0]["year"] == 2016

    assert education[1]["degree"] == "BTS Comptabilite"
    assert education[1]["institution"] == "Lycee Jean Moulin"
    assert education[1]["year"] == 2013


def test_extract_heuristics_includes_experiences_and_education() -> None:
    data = extract_heuristics(REALISTIC_CV)
    assert len(data["experiences"]) == 2
    assert len(data["education"]) == 2


def test_ground_education_years_prefers_document() -> None:
    from app.agents.cv_analyst import ground_education_years
    from app.schemas.profile import StructuredProfile

    profile = StructuredProfile.model_validate(
        {
            "education": [
                {
                    "degree": "Master Comptabilite Controle Audit",
                    "institution": "Universite de Madrid",
                    "year": 2018,
                }
            ]
        }
    )
    ground_education_years(
        profile,
        [
            {
                "degree": "Master Comptabilite Controle Audit",
                "institution": "Universite de Madrid",
                "year": 2016,
            }
        ],
    )
    assert profile.education[0].year == 2016
    assert any("corrigée" in warning for warning in profile.warnings)


def test_education_without_institution_is_valid() -> None:
    from app.schemas.profile import Education, StructuredProfile

    cv = """Camille Dupont
FORMATION
Licence Economie
2012
Master Finance
"""
    education = extract_education(cv)
    assert education, "au moins une formation attendue"
    for item in education:
        assert item["institution"] is not None
        assert item["degree"] is not None
        Education.model_validate(item)

    profile = StructuredProfile.model_validate(
        {
            "full_name": "Camille Dupont",
            "education": education,
            "experiences": extract_experiences(cv),
        }
    )
    assert len(profile.education) == len(education)
    assert all(item.institution == "" or isinstance(item.institution, str) for item in profile.education)