"""Rendu texte d'un CV structuré (utilisé par l'ATS et le Quality Controller)."""

from __future__ import annotations

from app.schemas.agents import GeneratedCv


def cv_to_text(cv: GeneratedCv) -> str:
    lines: list[str] = [cv.title, cv.summary]
    for exp in cv.sections.experience:
        lines.append(f"{exp.title} | {exp.company} | {exp.period}")
        lines.extend(exp.bullets)
    for edu in cv.sections.education:
        lines.append(f"{edu.degree} | {edu.institution} | {edu.year or ''}")
    lines.extend(cv.sections.skills.technical)
    lines.extend(cv.sections.skills.software)
    lines.extend(cv.sections.skills.languages)
    lines.extend(cv.sections.certifications)
    return "\n".join(line for line in lines if line)
