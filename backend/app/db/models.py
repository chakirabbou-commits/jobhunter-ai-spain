"""Modèles SQLAlchemy — miroir exécutable de `docs/03-database.md`.

Portabilité : les colonnes `embedding` sont stockées en JSON dans le MVP
(liste de flottants). En PostgreSQL, une migration Alembic les convertit en
`vector(1536)` (extension pgvector).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base

JSONVariant = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(enum_cls: type[PyEnum], name: str) -> Enum:
    return Enum(enum_cls, name=name, native_enum=False, length=32, validate_strings=True)


# --------------------------------------------------------------------------- #
# Énumérations
# --------------------------------------------------------------------------- #
class EvidenceStatus(str, PyEnum):
    VERIFIED = "verified"
    INFERRED = "inferred"
    UNVERIFIED = "unverified"


class JobStatus(str, PyEnum):
    DISCOVERED = "discovered"
    VERIFIED = "verified"
    EXPIRED = "expired"
    DUPLICATE = "duplicate"
    MATCHED = "matched"
    SHORTLISTED = "shortlisted"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class Recommendation(str, PyEnum):
    STRONG_APPLY = "strong_apply"
    APPLY = "apply"
    CONSIDER = "consider"
    SKIP = "skip"


class DocumentKind(str, PyEnum):
    CV = "cv"
    COVER_LETTER = "cover_letter"


class DocumentFormat(str, PyEnum):
    DOCX = "docx"
    PDF = "pdf"
    TXT = "txt"


class ApplicationStatus(str, PyEnum):
    DRAFT = "draft"
    READY = "ready"
    SENT = "sent"
    ACKNOWLEDGED = "acknowledged"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    NO_RESPONSE = "no_response"


class RunStatus(str, PyEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BUDGET_EXCEEDED = "budget_exceeded"


class StepStatus(str, PyEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentName(str, PyEnum):
    CV_ANALYST = "cv_analyst"
    PROFILE_MANAGER = "profile_manager"
    COMPANY_HUNTER = "company_hunter"
    JOB_HUNTER = "job_hunter"
    JOB_MATCHER = "job_matcher"
    CV_OPTIMIZER = "cv_optimizer"
    ATS_EVALUATOR = "ats_evaluator"
    COVER_LETTER = "cover_letter"
    QUALITY_CONTROLLER = "quality_controller"
    APPLICATION_MANAGER = "application_manager"


class RemoteType(str, PyEnum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"


# --------------------------------------------------------------------------- #
# Identité
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    locale: Mapped[str] = mapped_column(String(8), default="fr", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    agent_settings: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profiles: Mapped[list["Profile"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    search_configs: Mapped[list["SearchConfig"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    headline: Mapped[str | None] = mapped_column(String(255))
    summary: Mapped[str | None] = mapped_column(Text)
    years_experience: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    original_cv_path: Mapped[str | None] = mapped_column(String(512))
    original_cv_filename: Mapped[str | None] = mapped_column(String(255))
    original_cv_sha256: Mapped[str | None] = mapped_column(String(64))
    experiences: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    education: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    skills: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    software: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    languages: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    certifications: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    strengths: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    gaps: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    suggested_titles: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    contact: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(JSONVariant)
    validated_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="profiles")


# --------------------------------------------------------------------------- #
# Critères de recherche
# --------------------------------------------------------------------------- #
class SearchConfig(Base):
    __tablename__ = "search_configs"
    __table_args__ = (UniqueConstraint("user_id", "name", name="ux_search_config_user_name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="search_configs")
    versions: Mapped[list["CriteriaVersion"]] = relationship(
        back_populates="search_config", cascade="all, delete-orphan"
    )


class CriteriaVersion(Base):
    __tablename__ = "criteria_versions"
    __table_args__ = (
        UniqueConstraint("search_config_id", "version", name="ux_criteria_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    search_config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("search_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    criteria: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    search_config: Mapped[SearchConfig] = relationship(back_populates="versions")


class ScoringWeights(Base):
    __tablename__ = "scoring_weights"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    experience: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=25, nullable=False)
    skills: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=25, nullable=False)
    languages: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=15, nullable=False)
    software: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=15, nullable=False)
    seniority: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=10, nullable=False)
    sector: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=10, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    def as_dict(self) -> dict[str, float]:
        return {
            "experience": float(self.experience),
            "skills": float(self.skills),
            "languages": float(self.languages),
            "software": float(self.software),
            "seniority": float(self.seniority),
            "sector": float(self.sector),
        }


# --------------------------------------------------------------------------- #
# Entreprises
# --------------------------------------------------------------------------- #
class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (UniqueConstraint("normalized_name", "country", name="ux_company_name_country"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    province: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(2), default="ES", nullable=False)
    website: Mapped[str | None] = mapped_column(String(512))
    careers_url: Mapped[str | None] = mapped_column(String(512))
    sector: Mapped[str | None] = mapped_column(String(120))
    size_estimate: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)
    french_market_link: Mapped[str | None] = mapped_column(Text)
    french_speaking_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[EvidenceStatus] = mapped_column(
        _enum(EvidenceStatus, "evidence_status"), default=EvidenceStatus.UNVERIFIED, nullable=False
    )
    embedding: Mapped[list[float] | None] = mapped_column(JSONVariant)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    evidence: Mapped[list["CompanyEvidence"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["Job"]] = relationship(back_populates="company")


class CompanyEvidence(Base):
    __tablename__ = "company_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claim_type: Mapped[str] = mapped_column(String(64), nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped[Company] = relationship(back_populates="evidence")


# --------------------------------------------------------------------------- #
# Offres
# --------------------------------------------------------------------------- #
class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "source_url", name="ux_job_source_url"),
        Index("ix_jobs_hash", "description_hash"),
        Index("ix_jobs_published", "published_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("companies.id", ondelete="SET NULL"), index=True
    )
    company_name_raw: Mapped[str] = mapped_column(String(255), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    province: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(2), default="ES", nullable=False)
    published_at: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    description_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    skills: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    software: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    languages: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    experience_years_min: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    seniority: Mapped[str | None] = mapped_column(String(32))
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    contract_type: Mapped[str | None] = mapped_column(String(64))
    remote_type: Mapped[RemoteType | None] = mapped_column(_enum(RemoteType, "remote_type"))
    sector: Mapped[str | None] = mapped_column(String(120))
    french_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    french_desired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    language_of_posting: Mapped[str | None] = mapped_column(String(8))
    status: Mapped[JobStatus] = mapped_column(
        _enum(JobStatus, "job_status"), default=JobStatus.DISCOVERED, nullable=False
    )
    duplicate_of: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("jobs.id", ondelete="SET NULL")
    )
    embedding: Mapped[list[float] | None] = mapped_column(JSONVariant)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    company: Mapped[Company | None] = relationship(back_populates="jobs")
    matches: Mapped[list["JobMatch"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobMatch(Base):
    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("job_id", "profile_id", "search_config_id", name="ux_match"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    search_config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("search_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, index=True)
    subscores: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    weights_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    matched_skills: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    missing_skills: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    strengths: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    weaknesses: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)
    recommendation: Mapped[Recommendation | None] = mapped_column(
        _enum(Recommendation, "match_recommendation")
    )
    score_flags: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    job: Mapped[Job] = relationship(back_populates="matches")


# --------------------------------------------------------------------------- #
# Documents
# --------------------------------------------------------------------------- #
class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[DocumentKind] = mapped_column(_enum(DocumentKind, "document_kind"), nullable=False)
    language: Mapped[str] = mapped_column(String(2), default="fr", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_original: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parent_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="SET NULL")
    )
    format: Mapped[DocumentFormat] = mapped_column(_enum(DocumentFormat, "document_format"), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_sha256: Mapped[str | None] = mapped_column(String(64))
    content: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    ats_score: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluations: Mapped[list["AtsEvaluation"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class AtsEvaluation(Base):
    __tablename__ = "ats_evaluations"
    __table_args__ = (UniqueConstraint("document_id", "cycle", name="ux_ats_cycle"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    issues: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    missing_keywords: Mapped[list[Any]] = mapped_column(JSONVariant, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    document: Mapped[Document] = relationship(back_populates="evaluations")


# --------------------------------------------------------------------------- #
# Candidatures
# --------------------------------------------------------------------------- #
class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="ux_application_user_job"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("job_matches.id", ondelete="SET NULL"))
    cv_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="SET NULL")
    )
    letter_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("documents.id", ondelete="SET NULL")
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        _enum(ApplicationStatus, "application_status"), default=ApplicationStatus.DRAFT, nullable=False
    )
    approved_by_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    follow_up_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    events: Mapped[list["ApplicationEvent"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    application: Mapped[Application] = relationship(back_populates="events")


# --------------------------------------------------------------------------- #
# Observabilité
# --------------------------------------------------------------------------- #
class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    search_config_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("search_configs.id", ondelete="SET NULL")
    )
    workflow: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        _enum(RunStatus, "run_status"), default=RunStatus.PENDING, nullable=False
    )
    input_summary: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    output_summary: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=0, nullable=False)
    llm_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    steps: Mapped[list["AgentStep"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="AgentStep.created_at"
    )


class AgentStep(Base):
    __tablename__ = "agent_steps"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent: Mapped[AgentName] = mapped_column(_enum(AgentName, "agent_name"), nullable=False)
    status: Mapped[StepStatus] = mapped_column(
        _enum(StepStatus, "step_status"), default=StepStatus.PENDING, nullable=False
    )
    cycle: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    input_digest: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    output_digest: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    run: Mapped[AgentRun] = relationship(back_populates="steps")


# --------------------------------------------------------------------------- #
# Configuration & audit
# --------------------------------------------------------------------------- #
class ProviderSetting(Base):
    __tablename__ = "provider_settings"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="ux_provider_user"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), default="tokenharbor", nullable=False)
    api_key_enc: Mapped[bytes | None] = mapped_column()
    base_url: Mapped[str | None] = mapped_column(String(255))
    model: Mapped[str] = mapped_column(String(64), default="deepseek-v4.1-flash", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    monthly_budget_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=15, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(512))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
