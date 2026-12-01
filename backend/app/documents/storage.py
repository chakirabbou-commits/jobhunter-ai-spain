"""Stockage sécurisé des fichiers (CV, documents générés).

Règles :
- nom de fichier généré (UUID), jamais le nom fourni par le client ;
- arborescence hors racine web ;
- hash SHA-256 pour vérifier l'intégrité et dédupliquer.
"""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from app.core.config import settings
from app.core.errors import UnsupportedFormatError

PDF_MAGIC = b"%PDF"
DOCX_MAGIC = b"PK\x03\x04"

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


def detect_format(content: bytes, filename: str) -> str:
    if content.startswith(PDF_MAGIC):
        return "pdf"
    if content.startswith(DOCX_MAGIC):
        return "docx"
    raise UnsupportedFormatError(
        "Le fichier n'est pas un PDF ou un DOCX valide (signature binaire incorrecte)."
    )


def save_upload(content: bytes, filename: str) -> tuple[Path, str, str]:
    """Sauvegarde un CV original. Retourne (chemin, sha256, format)."""
    settings.ensure_dirs()
    fmt = detect_format(content, filename)
    digest = hashlib.sha256(content).hexdigest()
    target = settings.storage_dir / "cv" / f"{uuid.uuid4().hex}.{fmt}"
    target.write_bytes(content)
    return target, digest, fmt


def save_document(content: bytes, suffix: str, subdir: str = "documents") -> tuple[Path, str]:
    settings.ensure_dirs()
    target = settings.storage_dir / subdir / f"{uuid.uuid4().hex}.{suffix.lstrip('.')}"
    target.write_bytes(content)
    return target, hashlib.sha256(content).hexdigest()


def relative_to_storage(path: Path) -> str:
    try:
        return str(path.relative_to(settings.storage_dir)).replace("\\", "/")
    except ValueError:
        return str(path)


def resolve_storage_path(relative: str) -> Path:
    """Résout un chemin relatif en empêchant toute traversée de répertoire."""
    root = settings.storage_dir.resolve()
    candidate = (root / relative).resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError("Chemin de fichier invalide")
    return candidate
