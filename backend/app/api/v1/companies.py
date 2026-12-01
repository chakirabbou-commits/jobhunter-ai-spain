"""Entreprises identifiées et preuves."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import NotFoundError, ValidationError
from app.core.urls import is_placeholder_url
from app.db.models import Company, CompanyEvidence, EvidenceStatus, utcnow
from app.matching import taxonomy
from app.schemas.api import CompanyDetail, CompanyOut, EvidenceCreate, EvidenceOut
from app.services import audit, criteria_service

router = APIRouter(prefix="/companies", tags=["companies"])


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


@router.get("", response_model=list[CompanyOut])
def list_companies(
    user: CurrentUser,
    db: DbSession,
    city: str | None = None,
    cities: str | None = None,
    countries: str | None = None,
    config_id: uuid.UUID | None = None,
    evidence_status: str | None = Query(None, alias="status"),
    min_confidence: int = 0,
    french_only: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[CompanyOut]:
    stmt = select(Company)
    if evidence_status:
        try:
            stmt = stmt.where(Company.status == EvidenceStatus(evidence_status))
        except ValueError as exc:
            raise ValidationError(f"Statut de preuve invalide : {evidence_status}") from exc
    if min_confidence:
        stmt = stmt.where(Company.confidence >= min_confidence)
    if french_only:
        stmt = stmt.where(Company.french_speaking_flag.is_(True))
    stmt = stmt.order_by(Company.confidence.desc()).limit(500)
    companies = list(db.scalars(stmt))

    target_countries = [item.upper() for item in _csv(countries)]
    target_cities = _csv(cities)
    if city:
        target_cities = [city]

    if config_id is not None:
        config = criteria_service.get_config(db, user.id, config_id)
        criteria = criteria_service.get_current_criteria(db, config)
        if not target_countries:
            target_countries = [item.upper() for item in criteria.countries]
        if not target_cities:
            target_cities = list(criteria.cities)

    target_city_norms = [
        taxonomy.normalize_text(item) for item in target_cities if item and item != "*"
    ]

    def matches(company: Company) -> bool:
        if target_countries and company.country.upper() not in target_countries:
            has_country_job = any(
                job.country.upper() in target_countries for job in company.jobs
            )
            if not has_country_job:
                return False
        if target_city_norms:
            city_norm = taxonomy.normalize_text(company.city or "")
            if not any(target in city_norm for target in target_city_norms):
                # Une entreprise sans ville connue peut avoir une offre dans le périmètre.
                has_city_job = any(
                    any(
                        target in taxonomy.normalize_text(job.city or "")
                        for target in target_city_norms
                    )
                    for job in company.jobs
                )
                if not has_city_job:
                    return False
        return True

    filtered = [company for company in companies if matches(company)]
    return out(list[CompanyOut], filtered[offset : offset + limit])


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(company_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CompanyDetail:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Entreprise introuvable.")
    detail = out(CompanyDetail, company)
    real_evidence = [item for item in company.evidence if not is_placeholder_url(item.source_url)]
    detail.evidence = out(list[EvidenceOut], real_evidence)
    return detail


@router.post("/{company_id}/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def add_evidence(
    company_id: uuid.UUID, payload: EvidenceCreate, user: CurrentUser, db: DbSession
) -> EvidenceOut:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Entreprise introuvable.")
    if is_placeholder_url(payload.source_url):
        raise ValidationError(
            "Lien de preuve invalide : les domaines de démonstration (example.es, localhost…) "
            "ne sont pas acceptés. Collez l'URL réelle de l'offre ou du site."
        )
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
