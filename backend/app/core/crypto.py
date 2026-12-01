"""Chiffrement symétrique des secrets stockés en base (clés fournisseur).

En production, `APP_ENCRYPTION_KEY` doit être une clé Fernet dédiée.
En développement, une clé est dérivée de `APP_SECRET_KEY` — ce n'est PAS
sûr en production et un avertissement est journalisé.
"""

from __future__ import annotations

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)


def _build_fernet() -> Fernet:
    raw = settings.app_encryption_key.strip()
    if raw:
        return Fernet(raw.encode())
    if settings.is_production:
        raise RuntimeError(
            "APP_ENCRYPTION_KEY est obligatoire en production "
            "(générer avec: python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\")"
        )
    logger.warning(
        "APP_ENCRYPTION_KEY absent : clé dérivée de APP_SECRET_KEY (développement uniquement)."
    )
    digest = hashlib.sha256(settings.app_secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


_fernet = _build_fernet()


def encrypt_secret(plaintext: str) -> bytes:
    return _fernet.encrypt(plaintext.encode())


def decrypt_secret(ciphertext: bytes) -> str:
    try:
        return _fernet.decrypt(ciphertext).decode()
    except InvalidToken as exc:  # pragma: no cover - dépend de la clé
        raise ValueError("Impossible de déchiffrer le secret (clé invalide).") from exc


def mask_secret(secret: str | None) -> str | None:
    if not secret:
        return None
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}…{secret[-4:]}"
