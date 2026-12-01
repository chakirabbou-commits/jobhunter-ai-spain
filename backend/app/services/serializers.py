"""Conversion entre lignes SQLAlchemy et schémas Pydantic."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.db.models import Profile
from app.schemas.profile import (
    Contact,
    Education,
    Experience,
    LanguageSkill,
    Skills,
    SoftwareSkill,
    StructuredProfile,
)


def profile_to_schema(row: Profile) -> StructuredProfile:
    contact = dict(row.contact or {})
    full_name = contact.pop("full_name", None)
    return StructuredProfile(
        full_name=full_name,
        headline=row.headline or "",
        summary=row.summary or "",
        years_experience_total=float(row.years_experience or 0),
        experiences=[Experience.model_validate(item) for item in (row.experiences or [])],
        education=[Education.model_validate(item) for item in (row.education or [])],
        skills=Skills.model_validate(row.skills or {}),
        software=[SoftwareSkill.model_validate(item) for item in (row.software or [])],
        languages=[LanguageSkill.model_validate(item) for item in (row.languages or [])],
        certifications=list(row.certifications or []),
        strengths=list(row.strengths or []),
        gaps=list(row.gaps or []),
        suggested_titles=list(row.suggested_titles or []),
        contact=Contact.model_validate(contact),
    )


def apply_structured(row: Profile, sp: StructuredProfile) -> None:
    row.headline = sp.headline or None
    row.summary = sp.summary or None
    row.years_experience = Decimal(str(sp.years_experience_total)) if sp.years_experience_total else None
    row.experiences = [e.model_dump(mode="json") for e in sp.experiences]
    row.education = [e.model_dump(mode="json") for e in sp.education]
    row.skills = sp.skills.model_dump(mode="json")
    row.software = [s.model_dump(mode="json") for s in sp.software]
    row.languages = [lang.model_dump(mode="json") for lang in sp.languages]
    row.certifications = list(sp.certifications)
    row.strengths = list(sp.strengths)
    row.gaps = list(sp.gaps)
    row.suggested_titles = list(sp.suggested_titles)
    contact = sp.contact.model_dump(mode="json")
    if sp.full_name:
        contact["full_name"] = sp.full_name
    row.contact = contact


def document_contact(row: Profile) -> dict[str, Any]:
    contact = dict(row.contact or {})
    return contact
