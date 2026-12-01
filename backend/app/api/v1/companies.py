"""Entreprises identifiées et preuves."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import NotFoundError, ValidationError
from app.db.models import Company, CompanyEvidence, EvidenceStatus, utcnow
from app.schemas.api import CompanyDetail, CompanyOut, EvidenceCreate, EvidenceOut
from app.services import audit

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", response_model=list[CompanyOut])
def list_companies(
    user: CurrentUser,
    db: DbSession,
    city: str | None = None,
    evidence_status: str | None = Query(None, alias="status"),
    min_confidence: int = 0,
    french_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[CompanyOut]:
    stmt = select(Company)
    if city:
        stmt = stmt.where(Company.city == city)
    if evidence_status:
        try:
            stmt = stmt.where(Company.status == EvidenceStatus(evidence_status))
        except ValueError as exc:
            raise ValidationError(f"Statut de preuve invalide : {evidence_status}") from exc
    if min_confidence:
        stmt = stmt.where(Company.confidence >= min_confidence)
    if french_only:
        stmt = stmt.where(Company.french_speaking_flag.is_(True))
    stmt = stmt.order_by(Company.confidence.desc()).limit(limit).offset(offset)
    return out(list[CompanyOut], list(db.scalars(stmt)))


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(company_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CompanyDetail:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Entreprise introuvable.")
    detail = out(CompanyDetail, company)
    detail.evidence = out(list[EvidenceOut], company.evidence)
    return detail


@router.post("/{company_id}/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def add_evidence(
    company_id: uuid.UUID, payload: EvidenceCreate, user: CurrentUser, db: DbSession
) -> EvidenceOut:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Entreprise introuvable.")
    evidence = CompanyEvidence(
        company_id=company.id,
        claim_type=payload.claim_type,
        quote=payload.quote,
        source_url=payload.source_url,
    )
    db.add(evidence)
    audit.log(
        db, user_id=user.id, action="company.evidence_add", entity="company", entity_id=company.id
    )
    db.commit()
    db.refresh(evidence)
    return out(EvidenceOut, evidence)


@router.post("/{company_id}/verify", response_model=CompanyOut)
def verify_company(company_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CompanyOut:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Entreprise introuvable.")
    if not company.evidence:
        raise NotFoundError("Aucune preuve à vérifier : ajoutez une preuve sourcée d'abord.")

    company.status = EvidenceStatus.VERIFIED
    company.confidence = max(company.confidence, 80)
    company.french_speaking_flag = True
    company.last_verified_at = utcnow()
    for evidence in company.evidence:
        evidence.verified_at = evidence.verified_at or utcnow()
        evidence.verified_by = user.id
    audit.log(
        db, user_id=user.id, action="company.verify", entity="company", entity_id=company.id
    )
    db.commit()
    db.refresh(company)
    return out(CompanyOut, company)
