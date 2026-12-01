"""Import et analyse du CV."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession, out
from app.core.config import settings
from app.core.errors import FileTooLargeError, NotFoundError
from app.db.models import DocumentFormat, Profile
from app.documents.parse import extract_text
from app.documents.storage import relative_to_storage, resolve_storage_path, save_upload
from app.schemas.api import CvUploadResponse
from app.services import audit, profile_service
from app.services.run_service import execute_cv_analysis

router = APIRouter(prefix="/cv", tags=["cv"])


@router.post("/upload", response_model=CvUploadResponse)
async def upload_cv(
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> CvUploadResponse:
    content = await file.read()
    max_bytes = settings.upload_max_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise FileTooLargeError(f"Le fichier dépasse {settings.upload_max_mb} Mo.")

    path, sha256, fmt = save_upload(content, file.filename or "cv.pdf")
    text = extract_text(path, fmt)

    original = profile_service.record_original_document(
        db,
        user=user,
        path=path,
        filename=file.filename or f"cv.{fmt}",
        sha256=sha256,
        fmt=fmt,
    )
    db.commit()

    profile, structured, run = await execute_cv_analysis(
        db, user=user, cv_text=text, filename=file.filename or f"cv.{fmt}"
    )

    profile.original_cv_path = relative_to_storage(path)
    profile.original_cv_filename = file.filename or f"cv.{fmt}"
    profile.original_cv_sha256 = sha256
    original.content = {**(original.content or {}), "profile_id": str(profile.id)}
    db.commit()

    audit.log(
        db,
        user_id=user.id,
        action="cv.upload",
        entity="profile",
        entity_id=profile.id,
        payload={"filename": file.filename, "format": fmt, "sha256": sha256},
    )
    db.commit()

    return CvUploadResponse(
        profile_id=str(profile.id),
        run_id=str(run.id),
        structured=structured.model_dump(mode="json"),
        warnings=structured.warnings,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
    )


@router.post("/analyze/{profile_id}", response_model=CvUploadResponse)
async def analyze_again(
    profile_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> CvUploadResponse:
    profile = db.get(Profile, profile_id)
    if profile is None or profile.user_id != user.id or not profile.original_cv_path:
        raise NotFoundError("CV original introuvable pour cet utilisateur.")

    path = resolve_storage_path(profile.original_cv_path)
    if not path.exists():
        raise NotFoundError("Le fichier CV original n'existe plus sur le disque.")

    fmt = DocumentFormat.PDF.value if path.suffix.lower() == ".pdf" else DocumentFormat.DOCX.value
    text = extract_text(path, fmt)
    new_profile, structured, run = await execute_cv_analysis(
        db, user=user, cv_text=text, filename=profile.original_cv_filename or path.name
    )
    new_profile.original_cv_path = profile.original_cv_path
    new_profile.original_cv_filename = profile.original_cv_filename
    new_profile.original_cv_sha256 = profile.original_cv_sha256
    db.commit()

    return CvUploadResponse(
        profile_id=str(new_profile.id),
        run_id=str(run.id),
        structured=structured.model_dump(mode="json"),
        warnings=structured.warnings,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
    )


@router.get("/original/{profile_id}")
def download_original(profile_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    profile = db.get(Profile, profile_id)
    if profile is None or profile.user_id != user.id or not profile.original_cv_path:
        raise NotFoundError("CV original introuvable.")
    path = resolve_storage_path(profile.original_cv_path)
    if not path.exists():
        raise NotFoundError("Fichier absent du stockage.")
    media_type = "application/pdf" if path.suffix.lower() == ".pdf" else (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path, filename=profile.original_cv_filename or path.name, media_type=media_type)
