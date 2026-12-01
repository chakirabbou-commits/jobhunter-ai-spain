"""Génération de documents DOCX (CV et lettre de motivation).

Contraintes ATS :
- pas de tableaux, pas de colonnes, pas de zones de texte ;
- titres de rubriques standards ;
- police unique, tailles hiérarchisées ;
- texte réellement extractible.
"""

from __future__ import annotations

import io
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from app.documents.date_format import format_location, format_period
from app.schemas.agents import CoverLetterOutput, GeneratedCv

SECTION_TITLES = {
    "fr": {
        "profile": "Profil professionnel",
        "experience": "Expérience professionnelle",
        "education": "Formation",
        "skills": "Compétences",
        "software": "Logiciels",
        "languages": "Langues",
        "certifications": "Certifications",
    },
    "es": {
        "profile": "Perfil profesional",
        "experience": "Experiencia profesional",
        "education": "Formación",
        "skills": "Competencias",
        "software": "Herramientas informáticas",
        "languages": "Idiomas",
        "certifications": "Certificaciones",
    },
    "en": {
        "profile": "Professional profile",
        "experience": "Professional experience",
        "education": "Education",
        "skills": "Skills",
        "software": "Software",
        "languages": "Languages",
        "certifications": "Certifications",
    },
}


def _new_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    return doc


def _heading(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    run = paragraph.add_run(text.upper())
    run.bold = True
    run.font.size = Pt(11)
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(4)


def _bullet(doc: Document, text: str) -> None:
    doc.add_paragraph(text, style="List Bullet")


def render_cv_docx(cv: GeneratedCv, contact: dict[str, Any]) -> bytes:
    labels = SECTION_TITLES.get(cv.language, SECTION_TITLES["fr"])
    doc = _new_document()

    name = contact.get("full_name") or contact.get("name") or ""
    if name:
        title = doc.add_paragraph()
        run = title.add_run(str(name))
        run.bold = True
        run.font.size = Pt(20)
        title.paragraph_format.space_after = Pt(0)

    headline = doc.add_paragraph()
    run = headline.add_run(cv.title)
    run.font.size = Pt(12)
    run.italic = True

    contact_bits = [
        str(contact.get(key))
        for key in ("email", "phone", "city", "linkedin")
        if contact.get(key)
    ]
    if contact_bits:
        line = doc.add_paragraph(" · ".join(contact_bits))
        line.runs[0].font.size = Pt(9)

    if cv.summary:
        _heading(doc, labels["profile"])
        doc.add_paragraph(cv.summary)

    if cv.sections.experience:
        _heading(doc, labels["experience"])
        for exp in cv.sections.experience:
            header = doc.add_paragraph()
            run = header.add_run(f"{exp.title} — {exp.company}")
            run.bold = True
            header.paragraph_format.space_after = Pt(0)
            meta_parts = [
                format_location(exp.city, exp.country, cv.language),
                format_period(exp.period, cv.language),
            ]
            meta = doc.add_paragraph(" ".join(p for p in meta_parts if p))
            meta.runs[0].font.size = Pt(9)
            meta.runs[0].italic = True
            for bullet in exp.bullets:
                _bullet(doc, bullet)

    if cv.sections.education:
        _heading(doc, labels["education"])
        for edu in cv.sections.education:
            line = doc.add_paragraph()
            line.add_run(f"{edu.degree} — {edu.institution}").bold = True
            if edu.year:
                line.add_run(f" ({edu.year})")

    if cv.sections.skills.technical:
        _heading(doc, labels["skills"])
        doc.add_paragraph(" • ".join(cv.sections.skills.technical))

    if cv.sections.skills.software:
        _heading(doc, labels["software"])
        doc.add_paragraph(" • ".join(cv.sections.skills.software))

    if cv.sections.skills.languages:
        _heading(doc, labels["languages"])
        doc.add_paragraph(" • ".join(cv.sections.skills.languages))

    if cv.sections.certifications:
        _heading(doc, labels["certifications"])
        for cert in cv.sections.certifications:
            _bullet(doc, cert)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def render_letter_docx(letter: CoverLetterOutput, contact: dict[str, Any], company: str) -> bytes:
    doc = _new_document()
    name = contact.get("full_name") or ""
    contact_bits = [str(contact.get(k)) for k in ("email", "phone", "city") if contact.get(k)]

    if name:
        header = doc.add_paragraph()
        header.add_run(name).bold = True
        header.runs[0].font.size = Pt(13)
    if contact_bits:
        line = doc.add_paragraph(" · ".join(contact_bits))
        line.runs[0].font.size = Pt(9)

    doc.add_paragraph("")
    recipient = doc.add_paragraph(company)
    recipient.runs[0].bold = True

    if letter.subject_line:
        doc.add_paragraph("")
        subject = doc.add_paragraph()
        subject.add_run(letter.subject_line).bold = True

    doc.add_paragraph("")
    for block in letter.body.split("\n\n"):
        paragraph = doc.add_paragraph(block.strip())
        paragraph.paragraph_format.space_after = Pt(8)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    doc.add_paragraph("")
    signature = doc.add_paragraph(name or "")
    signature.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
