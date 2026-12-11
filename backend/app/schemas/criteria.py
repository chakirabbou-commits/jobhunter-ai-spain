"""Schémas Pydantic — critères de recherche dynamiques et pondérations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.ingestion.urlbuilder import ETT_AGENCY_IDS

# Villes normalisées (nom officiel espagnol)
CITY_CANON: dict[str, str] = {
    "madrid": "Madrid",
    "barcelona": "Barcelona",
    "barcelone": "Barcelona",
    "valencia": "Valencia",
    "valence": "Valencia",
    "malaga": "Málaga",
    "málaga": "Málaga",
    "sevilla": "Sevilla",
    "séville": "Sevilla",
    "seville": "Sevilla",
    "zaragoza": "Zaragoza",
    "bilbao": "Bilbao",
    "murcia": "Murcia",
    "alicante": "Alicante",
    "valladolid": "Valladolid",
    "granada": "Granada",
    "palma": "Palma",
    "las palmas": "Las Palmas",
    "santa cruz de tenerife": "Santa Cruz de Tenerife",
}

REMOTE_TYPES = ("onsite", "hybrid", "remote")
CONTRACT_TYPES = ("indefinido", "temporal", "autonomo", "practicas", "formacion")


class LanguageRequirement(BaseModel):
    language: str
    min_level: str = "B1"
    required: bool = False

    @field_validator("language")
    @classmethod
    def _lower(cls, v: str) -> str:
        mapping = {
            "français": "fr", "frances": "fr", "francés": "fr", "french": "fr",
            "espagnol": "es", "español": "es", "spanish": "es",
            "anglais": "en", "inglés": "en", "english": "en",
        }
        key = v.strip().lower()
        return mapping.get(key, key)

    @field_validator("min_level")
    @classmethod
    def _upper(cls, v: str) -> str:
        v = v.strip().upper()
        return "native" if v in ("NATIVE", "NATIF") else v


class SearchCriteria(BaseModel):
    countries: list[str] = Field(default_factory=lambda: ["ES"])
    cities: list[str] = Field(default_factory=lambda: ["Madrid", "Barcelona", "Valencia", "Málaga", "Sevilla"])
    sectors: list[str] = Field(
        default_factory=lambda: ["accounting", "audit", "finance", "tax", "controlling"]
    )
    job_titles: list[str] = Field(
        default_factory=lambda: [
            "Financial Accountant",
            "Contable",
            "Accounts Payable",
            "Accounts Receivable",
            "Financial Controller",
            "Responsable Administrativo y Financiero",
        ]
    )
    salary_min: int | None = Field(None, ge=0, le=500_000)
    salary_max: int | None = Field(None, ge=0, le=500_000)
    currency: str = "EUR"
    experience_min_years: float = Field(0, ge=0, le=50)
    experience_max_years: float = Field(25, ge=0, le=50)
    languages: list[LanguageRequirement] = Field(
        default_factory=lambda: [
            LanguageRequirement(language="fr", min_level="B2", required=True),
            LanguageRequirement(language="es", min_level="B1", required=False),
            LanguageRequirement(language="en", min_level="B1", required=False),
        ]
    )
    remote_types: list[str] = Field(default_factory=lambda: list(REMOTE_TYPES))
    contract_types: list[str] = Field(default_factory=lambda: list(CONTRACT_TYPES))
    company_sizes: list[str] = Field(default_factory=lambda: ["small", "medium", "large", "enterprise"])
    require_french_market_link: bool = True
    french_requirement: Literal["required", "desired", "any"] = "desired"
    spanish_level_min: str = "B1"
    software: list[str] = Field(default_factory=lambda: ["SAP", "Excel", "Sage", "Oracle", "Power BI"])
    published_within_days: int = Field(30, ge=1, le=365)
    min_match_score: float = Field(65, ge=0, le=100)
    max_jobs_per_run: int = Field(40, ge=1, le=500)
    exclude_companies: list[str] = Field(default_factory=list)
    # Sources autorisées : [{"kind":"greenhouse","identifier":"acme","company_name":"Acme"}]
    sources: list[dict] = Field(default_factory=list)
    # Agences d'intérim (ETT) activées pour la recherche assistée (ids du catalogue).
    agencies: list[str] = Field(default_factory=lambda: list(ETT_AGENCY_IDS))
    notes: str = ""

    @field_validator("agencies")
    @classmethod
    def _valid_agencies(cls, v: list[str]) -> list[str]:
        allowed = set(ETT_AGENCY_IDS)
        out = [item.strip().lower() for item in v if item and item.strip()]
        unknown = [item for item in out if item not in allowed]
        if unknown:
            raise ValueError(f"Agence d'intérim non supportée: {unknown} (attendu: {sorted(allowed)})")
        return list(dict.fromkeys(out))

    @field_validator("sources")
    @classmethod
    def _valid_sources(cls, v: list[dict]) -> list[dict]:
        allowed = {
            "greenhouse",
            "lever",
            "recruitee",
            "rss",
            "francetravail",
            "adzuna",
            "arbeitnow",
            "remotive",
            "jobicy",
            "himalayas",
        }
        for source in v:
            if not isinstance(source, dict):
                raise ValueError("Chaque source doit être un objet")
            kind = str(source.get("kind", "")).lower()
            if kind not in allowed:
                raise ValueError(f"Source non supportée: {kind} (attendu: {sorted(allowed)})")
            if kind not in ("francetravail", "adzuna", "arbeitnow", "remotive", "jobicy", "himalayas") and not source.get("identifier"):
                raise ValueError("Chaque source doit avoir un 'identifier'")
        return v

    @field_validator("cities")
    @classmethod
    def _canon_cities(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for city in v:
            key = city.strip().lower()
            out.append(CITY_CANON.get(key, city.strip()))
        return list(dict.fromkeys(out))

    @field_validator("remote_types")
    @classmethod
    def _valid_remote(cls, v: list[str]) -> list[str]:
        for item in v:
            if item not in REMOTE_TYPES:
                raise ValueError(f"Modalité invalide: {item} (attendu: {REMOTE_TYPES})")
        return v

    @field_validator("spanish_level_min")
    @classmethod
    def _valid_spanish(cls, v: str) -> str:
        allowed = {"A1", "A2", "B1", "B2", "C1", "C2", "native"}
        if v.upper() not in allowed:
            raise ValueError(f"Niveau espagnol invalide: {v}")
        return v.upper()

    @model_validator(mode="after")
    def _coherence(self) -> "SearchCriteria":
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("salary_min ne peut pas dépasser salary_max")
        if self.experience_min_years > self.experience_max_years:
            raise ValueError("experience_min_years ne peut pas dépasser experience_max_years")
        return self


class ScoringWeightsSchema(BaseModel):
    experience: float = Field(25, ge=0, le=100)
    skills: float = Field(25, ge=0, le=100)
    languages: float = Field(15, ge=0, le=100)
    software: float = Field(15, ge=0, le=100)
    seniority: float = Field(10, ge=0, le=100)
    sector: float = Field(10, ge=0, le=100)

    @model_validator(mode="after")
    def _total_positive(self) -> "ScoringWeightsSchema":
        if sum(self.model_dump().values()) <= 0:
            raise ValueError("La somme des poids doit être strictement positive")
        return self

    def normalized(self) -> dict[str, float]:
        total = sum(self.model_dump().values())
        return {k: v / total for k, v in self.model_dump().items()}


DEFAULT_CRITERIA = SearchCriteria()
