"""Schémas Pydantic — profil professionnel structuré (sortie de CV ANALYST)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2", "native")
SoftwareLevel = Literal["basic", "intermediate", "advanced", "expert"]


class Experience(BaseModel):
    company: str
    title: str
    city: str | None = None
    country: str | None = None
    start: str | None = Field(None, description="YYYY-MM")
    end: str | None = Field(None, description="YYYY-MM ou null si en cours")
    is_current: bool = False
    sector: str | None = None
    missions: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class Education(BaseModel):
    degree: str = ""
    institution: str = ""
    year: int | None = None
    eqf_level: int | None = None


class SoftwareSkill(BaseModel):
    name: str
    level: SoftwareLevel = "intermediate"

    @field_validator("level", mode="before")
    @classmethod
    def _normalize_level(cls, v: object) -> str:
        raw = str(v or "intermediate").strip().lower()
        mapping = {
            "basic": "basic", "notions": "basic", "débutant": "basic", "debutant": "basic",
            "intermediate": "intermediate", "intermédiaire": "intermediate",
            "intermediaire": "intermediate", "moyen": "intermediate",
            "advanced": "advanced", "avancé": "advanced", "avance": "advanced",
            "expert": "expert", "fluent": "advanced", "professional": "advanced",
            "professionnel": "advanced",
        }
        return mapping.get(raw, "intermediate")


class LanguageSkill(BaseModel):
    language: str
    level: str = "B1"
    level_source: Literal["stated", "inferred"] = "stated"

    @field_validator("level", mode="before")
    @classmethod
    def _valid_level(cls, v: object) -> str:
        raw = str(v or "B1").strip().upper().replace("+", "")
        aliases = {
            "NATIVE": "native", "NATIF": "native", "NATIVE ": "native",
            "MATERNA": "native", "MATERNELLE": "native", "LANGUE MATERNELLE": "native",
            "BILINGUE": "native", "BILINGUAL": "native", "BILINGÜE": "native",
            "FLUENT": "C1", "COURANT": "C1", "COURANTE": "C1",
            "PROFESSIONAL": "C1", "PROFESSIONNEL": "C1",
            "INTERMEDIATE": "B2", "INTERMÉDIAIRE": "B2", "INTERMEDIAIRE": "B2",
            "BASIC": "A2", "DÉBUTANT": "A2", "DEBUTANT": "A2",
        }
        if raw in aliases:
            return aliases[raw]
        for level in CEFR_LEVELS:
            if raw.startswith(level.upper()):
                return level
        return "B1"

    @field_validator("level_source", mode="before")
    @classmethod
    def _normalize_source(cls, v: object) -> str:
        raw = str(v or "stated").strip().lower()
        return "inferred" if raw in {
            "inferred", "estimated", "deduced", "déduit", "deduit", "guess", "guessed",
        } else "stated"

    @field_validator("language")
    @classmethod
    def _normalize_language(cls, v: str) -> str:
        return v.strip().lower()


class Skills(BaseModel):
    accounting: list[str] = Field(default_factory=list)
    finance: list[str] = Field(default_factory=list)
    audit_tax: list[str] = Field(default_factory=list)
    reporting: list[str] = Field(default_factory=list)
    other: list[str] = Field(default_factory=list)

    def all_skills(self) -> list[str]:
        return [s for group in (self.accounting, self.finance, self.audit_tax, self.reporting, self.other) for s in group]


class Contact(BaseModel):
    email: str | None = None
    phone: str | None = None
    linkedin: str | None = None
    city: str | None = None
    country: str | None = None


class StructuredProfile(BaseModel):
    full_name: str | None = None
    headline: str = ""
    summary: str = ""
    years_experience_total: float = 0.0
    experiences: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    skills: Skills = Field(default_factory=Skills)
    software: list[SoftwareSkill] = Field(default_factory=list)
    languages: list[LanguageSkill] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    suggested_titles: list[str] = Field(default_factory=list)
    contact: Contact = Field(default_factory=Contact)
    warnings: list[str] = Field(default_factory=list)

    def skill_names(self) -> list[str]:
        return self.skills.all_skills()

    def software_names(self) -> list[str]:
        return [s.name for s in self.software]

    def language_map(self) -> dict[str, str]:
        return {lang.language: lang.level for lang in self.languages}


class ProfileUpdate(BaseModel):
    """Édition manuelle par l'utilisateur (champs partiels)."""

    headline: str | None = None
    summary: str | None = None
    years_experience: float | None = None
    contact: Contact | None = None
    strengths: list[str] | None = None
    gaps: list[str] | None = None
    suggested_titles: list[str] | None = None


class ProfileOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    full_name: str | None = None
    version: int
    headline: str | None
    summary: str | None
    years_experience: float | None
    experiences: list[Any] = Field(default_factory=list)
    education: list[Any] = Field(default_factory=list)
    skills: dict = Field(default_factory=dict)
    software: list[Any] = Field(default_factory=list)
    languages: list[Any] = Field(default_factory=list)
    certifications: list[Any] = Field(default_factory=list)
    strengths: list[Any] = Field(default_factory=list)
    gaps: list[Any] = Field(default_factory=list)
    suggested_titles: list[Any] = Field(default_factory=list)
    contact: dict = Field(default_factory=dict)
    validated_by_user: bool
    original_cv_filename: str | None = None
