"""Rendu PDF ATS Pro (PyMuPDF Story) pour CV et lettres.

Mise en page volontairement sobre et lisible par les ATS :
- une seule colonne, aucun tableau ni cadre ;
- titres de rubriques standards, texte réellement extractible ;
- police sans-serif, hiérarchie claire, marges régulières.
"""

from __future__ import annotations

import html
import io
from datetime import date
from typing import Any

import pymupdf

from app.documents.date_format import MONTHS, format_location, format_period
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

BASE_CSS = """
body { font-family: sans-serif; font-size: 10.5pt; color: #111827; line-height: 1.38; }
h1 { font-size: 22pt; margin: 0 0 2pt 0; color: #0f172a; }
h2 { font-size: 11pt; margin: 13pt 0 5pt 0; color: #0f172a; text-transform: uppercase;
     letter-spacing: 0.6pt; border-bottom: 1pt solid #94a3b8; padding-bottom: 2pt; }
p { margin: 3pt 0; }
.small { font-size: 9pt; color: #475569; }
.role { font-size: 12pt; color: #1e293b; margin: 0 0 3pt 0; }
.job { font-size: 10.8pt; font-weight: bold; color: #0f172a; margin: 8pt 0 1pt 0; }
.meta { font-size: 9pt; color: #475569; margin: 0 0 3pt 0; }
ul { margin: 2pt 0 4pt 14pt; padding: 0; }
li { margin: 1.5pt 0; }
"""


def _esc(value: Any) -> str:
    return html.escape(str(value or ""))


def _story_to_pdf(html_doc: str) -> bytes:
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (42, 40, -42, -40)
    story = pymupdf.Story(html=html_doc)
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()


def _contact_line(contact: dict[str, Any]) -> str:
    bits = [str(contact.get(key)) for key in ("email", "phone", "city", "linkedin") if contact.get(key)]
    return " • ".join(bits)


def render_cv_pdf(cv: GeneratedCv, contact: dict[str, Any]) -> bytes:
    labels = SECTION_TITLES.get(cv.language, SECTION_TITLES["fr"])
    name = contact.get("full_name") or contact.get("name") or ""
    parts: list[str] = ['<html><head><meta charset="utf-8"><style>', BASE_CSS, "</style></head><body>"]

    if name:
        parts.append(f"<h1>{_esc(name)}</h1>")
    if cv.title:
        parts.append(f'<p class="role">{_esc(cv.title)}</p>')
    contact_line = _contact_line(contact)
    if contact_line:
        parts.append(f'<p class="small">{_esc(contact_line)}</p>')

    if cv.summary:
        parts.append(f"<h2>{_esc(labels['profile'])}</h2>")
        parts.append(f"<p>{_esc(cv.summary)}</p>")

    if cv.sections.experience:
        parts.append(f"<h2>{_esc(labels['experience'])}</h2>")
        for exp in cv.sections.experience:
            parts.append(f'<p class="job">{_esc(exp.title)} — {_esc(exp.company)}</p>')
            meta = " ".join(
                part
                for part in (
                    format_location(exp.city, exp.country, cv.language),
                    format_period(exp.period, cv.language),
                )
                if part
            )
            if meta:
                parts.append(f'<p class="meta">{_esc(meta)}</p>')
            if exp.bullets:
                parts.append("<ul>")
                for bullet in exp.bullets:
                    parts.append(f"<li>{_esc(bullet)}</li>")
                parts.append("</ul>")

    if cv.sections.education:
        parts.append(f"<h2>{_esc(labels['education'])}</h2>")
        for edu in cv.sections.education:
            year = f" ({edu.year})" if edu.year else ""
            parts.append(f"<p><b>{_esc(edu.degree)}</b> — {_esc(edu.institution)}{_esc(year)}</p>")

    if cv.sections.skills.technical:
        parts.append(f"<h2>{_esc(labels['skills'])}</h2>")
        parts.append(f"<p>{_esc(' • '.join(cv.sections.skills.technical))}</p>")

    if cv.sections.skills.software:
        parts.append(f"<h2>{_esc(labels['software'])}</h2>")
        parts.append(f"<p>{_esc(' • '.join(cv.sections.skills.software))}</p>")

    if cv.sections.skills.languages:
        parts.append(f"<h2>{_esc(labels['languages'])}</h2>")
        parts.append(f"<p>{_esc(' • '.join(cv.sections.skills.languages))}</p>")

    if cv.sections.certifications:
        parts.append(f"<h2>{_esc(labels['certifications'])}</h2>")
        parts.append("<ul>")
        for cert in cv.sections.certifications:
            parts.append(f"<li>{_esc(cert)}</li>")
        parts.append("</ul>")

    parts.append("</body></html>")
    return _story_to_pdf("".join(parts))


def render_letter_pdf(
    letter: CoverLetterOutput, contact: dict[str, Any], company: str
) -> bytes:
    name = contact.get("full_name") or ""
    contact_line = _contact_line(contact)
    month = MONTHS.get(letter.language, MONTHS["fr"])[date.today().month - 1]
    today = f"{month} {date.today().year}"

    parts: list[str] = ['<html><head><meta charset="utf-8"><style>', BASE_CSS, "</style></head><body>"]
    if name:
        parts.append(f'<p class="job" style="font-size:14pt; margin:0 0 2pt 0;">{_esc(name)}</p>')
    if contact_line:
        parts.append(f'<p class="small">{_esc(contact_line)}</p>')
    parts.append(f'<p class="small" style="margin-top:14pt;">{_esc(today)}</p>')
    parts.append(f'<p style="margin-top:14pt;"><b>{_esc(company)}</b></p>')
    if letter.subject_line:
        parts.append(f'<p style="margin-top:14pt;"><b>{_esc(letter.subject_line)}</b></p>')
    for block in letter.body.split("\n\n"):
        text = block.strip()
        if text:
            parts.append(f'<p style="margin-top:9pt; text-align:justify;">{_esc(text)}</p>')
    parts.append(f'<p style="margin-top:18pt; text-align:right;">{_esc(name)}</p>')
    parts.append("</body></html>")
    return _story_to_pdf("".join(parts))