"""Schémas Pydantic — contrats de l'API REST."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.criteria import ScoringWeightsSchema, SearchCriteria


# --------------------------------------------------------------------------- #
# Auth / utilisateur
# --------------------------------------------------------------------------- #
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str | None = Field(None, max_length=255)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str | None
    locale: str
    is_admin: bool
    created_at: datetime


# --------------------------------------------------------------------------- #
# Profil
# --------------------------------------------------------------------------- #
class CvUploadResponse(BaseModel):
    profile_id: str
    run_id: str | None = None
    structured: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0


# --------------------------------------------------------------------------- #
# Recherche
# --------------------------------------------------------------------------- #
class SearchConfigCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    criteria: SearchCriteria = Field(default_factory=SearchCriteria)


class SearchConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    is_active: bool
    current_version: int
    created_at: datetime
    updated_at: datetime


class SearchConfigDetail(SearchConfigOut):
    criteria: SearchCriteria


class CriteriaUpdateRequest(BaseModel):
    criteria: SearchCriteria
    change_reason: str | None = None


class CriteriaVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version: int
    criteria: dict[str, Any]
    change_reason: str | None
    created_at: datetime


class WeightsOut(ScoringWeightsSchema):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- #
# Entreprises
# --------------------------------------------------------------------------- #
class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_type: str
    quote: str
    source_url: str | None
    verified_at: datetime | None
    created_at: datetime


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str | None
    country: str
    website: str | None
    careers_url: str | None
    sector: str | None
    size_estimate: str | None
    french_market_link: str | None
    french_speaking_flag: bool
    confidence: int
    status: str
    last_verified_at: datetime | None


class CompanyDetail(CompanyOut):
    evidence: list[EvidenceOut] = Field(default_factory=list)


class EvidenceCreate(BaseModel):
    claim_type: str = "other"
    quote: str = Field(min_length=3)
    source_url: str | None = None


# --------------------------------------------------------------------------- #
# Offres / matching
# --------------------------------------------------------------------------- #
class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company_name_raw: str
    city: str | None
    country: str
    source: str
    source_url: str
    published_at: date | None
    salary_min: float | None
    salary_max: float | None
    currency: str
    contract_type: str | None
    remote_type: str | None
    seniority: str | None
    french_required: bool
    french_desired: bool
    status: str
    last_verified_at: datetime | None


class JobDetail(JobOut):
    description: str
    skills: list[Any] = Field(default_factory=list)
    software: list[Any] = Field(default_factory=list)
    languages: list[Any] = Field(default_factory=list)
    experience_years_min: float | None = None
    sector: str | None = None


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    score: float
    subscores: dict[str, Any]
    weights_snapshot: dict[str, Any]
    matched_skills: list[Any]
    missing_skills: list[Any]
    strengths: list[Any]
    weaknesses: list[Any]
    rationale: str | None
    recommendation: str | None
    created_at: datetime


class MatchWithJob(BaseModel):
    match: MatchOut
    job: JobOut


class JobImportRequest(BaseModel):
    """Import manuel / capture assistée."""

    source: str = "manual"
    source_url: str
    title: str
    company_name: str
    description: str
    city: str | None = None
    published_at: date | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    contract_type: str | None = None
    remote_type: Literal["onsite", "hybrid", "remote"] | None = None


# --------------------------------------------------------------------------- #
# Runs
# --------------------------------------------------------------------------- #
class RunCreate(BaseModel):
    workflow: Literal["full_search", "cv_analysis"] = "full_search"
    search_config_id: str | None = None
    profile_id: str | None = None


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent: str
    status: str
    cycle: int
    tokens_in: int
    tokens_out: int
    latency_ms: int | None
    error: str | None
    created_at: datetime


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow: str
    status: str
    error: str | None
    tokens_in: int
    tokens_out: int
    cost_usd: float
    llm_calls: int
    started_at: datetime
    finished_at: datetime | None


class RunDetail(RunOut):
    steps: list[StepOut] = Field(default_factory=list)
    output_summary: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Documents
# --------------------------------------------------------------------------- #
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str | None
    kind: str
    language: str
    version: int
    is_original: bool
    format: str
    ats_score: int | None
    created_at: datetime


class DocumentDetail(DocumentOut):
    content: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Candidatures
# --------------------------------------------------------------------------- #
class ApplicationCreate(BaseModel):
    job_id: str
    match_id: str | None = None
    cv_document_id: str | None = None
    letter_document_id: str | None = None
    notes: str | None = None


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    payload: dict[str, Any]
    created_at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    match_id: str | None
    cv_document_id: str | None
    letter_document_id: str | None
    status: str
    approved_by_user: bool
    applied_at: datetime | None
    responded_at: datetime | None
    follow_up_at: datetime | None
    notes: str | None
    created_at: datetime


class ApplicationDetail(ApplicationOut):
    events: list[ApplicationEventOut] = Field(default_factory=list)


class ApplicationEventCreate(BaseModel):
    event_type: Literal["response", "interview", "offer", "rejected", "note", "acknowledged"]
    payload: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Réglages / stats
# --------------------------------------------------------------------------- #
class LlmSettingsOut(BaseModel):
    mode: str
    provider: str
    model: str
    base_url: str | None
    api_key_masked: str | None
    monthly_budget_usd: float
    is_active: bool


class LlmSettingsUpdate(BaseModel):
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    monthly_budget_usd: float | None = Field(None, ge=0, le=1000)


class AgentSettings(BaseModel):
    max_ats_cycles: int = 3
    max_qc_retries: int = 1
    ats_target_score: int = 80
    max_jobs_per_run: int = 40
    max_documents_per_run: int = 3
    llm_mode: str = "mock"


class AgentSettingsUpdate(BaseModel):
    max_ats_cycles: int | None = Field(None, ge=1, le=5)
    max_qc_retries: int | None = Field(None, ge=0, le=3)
    ats_target_score: int | None = Field(None, ge=0, le=100)
    max_jobs_per_run: int | None = Field(None, ge=1, le=500)
    max_documents_per_run: int | None = Field(None, ge=1, le=20)


class DashboardStats(BaseModel):
    jobs_found: int = 0
    jobs_compatible: int = 0
    companies_identified: int = 0
    cv_generated: int = 0
    letters_prepared: int = 0
    applications_sent: int = 0
    applications_answered: int = 0
    response_rate: float = 0.0
    best_matches: list[MatchOut] = Field(default_factory=list)
