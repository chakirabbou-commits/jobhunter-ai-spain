"""Documents générés (CV optimisés, lettres)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.agents.ats_evaluator import AtsEvaluatorAgent
from app.agents.base import AgentContext
from app.api.deps import CurrentUser, DbSession, out
from app.core.errors import NotFoundError, ValidationError
from app.db.models import AtsEvaluation, Document, DocumentKind, Job
from app.documents.storage import resolve_storage_path
from app.llm.budget import RunBudget
from app.schemas.agents import GeneratedCv
from app.schemas.api import DocumentDetail, DocumentOut
from app.services.job_service import job_to_normalized
from app.services.run_service import resolve_provider

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def list_documents(
    user: CurrentUser,
    db: DbSession,
    kind: str | None = None,
    job_id: uuid.UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
) -> list[DocumentOut]:
    stmt = select(Document).where(Document.user_id == user.id)
    if kind:
        try:
            stmt = stmt.where(Document.kind == DocumentKind(kind))
        except ValueError as exc:
            raise ValidationError(f"Type de document invalide : {kind}") from exc
    if job_id:
        stmt = stmt.where(Document.job_id == job_id)
    stmt = stmt.order_by(Document.created_at.desc()).limit(limit)
    return out(list[DocumentOut], list(db.scalars(stmt)))


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentDetail:
    document = _get_owned(db, user.id, document_id)
    return out(DocumentDetail, document)


@router.get("/{document_id}/download")
def download_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    document = _get_owned(db, user.id, document_id)
    path = resolve_storage_path(document.file_path)
    if not path.exists():
        raise NotFoundError("Fichier absent du stockage.")
    media_type = (
        "application/pdf"
        if document.format.value == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    filename = f"{document.kind.value}-{document.language}-v{document.version}.{document.format.value}"
    return FileResponse(path, filename=filename, media_type=media_type)


@router.get("/{document_id}/ats")
def get_ats(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    document = _get_owned(db, user.id, document_id)
    evaluations = db.scalars(
        select(AtsEvaluation)
        .where(AtsEvaluation.document_id == document.id)
        .order_by(AtsEvaluation.cycle)
    ).all()
    return [
        {
            "cycle": evaluation.cycle,
            "score": evaluation.score,
            "breakdown": evaluation.breakdown,
            "issues": evaluation.issues,
            "missing_keywords": evaluation.missing_keywords,
            "created_at": evaluation.created_at.isoformat(),
        }
        for evaluation in evaluations
    ]


@router.post("/{document_id}/ats")
async def reevaluate_ats(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    document = _get_owned(db, user.id, document_id)
    if document.kind != DocumentKind.CV:
        raise NotFoundError("Seul un CV peut être évalué par l'ATS.")
    if document.job_id is None:
        raise NotFoundError("Ce document n'est rattaché à aucune offre.")
    job = db.get(Job, document.job_id)
    if job is None:
        raise NotFoundError("Offre introuvable.")

    cv = GeneratedCv.model_validate(document.content)
    ctx = AgentContext(provider=resolve_provider(db, user), budget=RunBudget())
    previous = db.scalars(
        select(AtsEvaluation).where(AtsEvaluation.document_id == document.id)
    ).all()
    cycle = min(3, len(previous) + 1)

    report = await AtsEvaluatorAgent().run(
        {"cv": cv.model_dump(mode="json"), "job": job_to_normalized(job).model_dump(mode="json"), "cycle": cycle},
        ctx,
    )
    evaluation = AtsEvaluation(
        document_id=document.id,
        cycle=cycle,
        score=report["score"],
        breakdown=report["breakdown"],
        issues=report["issues"],
        missing_keywords=report["missing_keywords"],
    )
    db.add(evaluation)
    document.ats_score = report["score"]
    db.commit()
    return report


def _get_owned(db: DbSession, user_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if document is None:
        raise NotFoundError("Document introuvable.")
    return document
