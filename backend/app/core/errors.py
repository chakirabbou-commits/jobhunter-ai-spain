"""Erreurs applicatives normalisées.

Chaque erreur possède un `code` stable, consommé par le frontend pour
afficher un message localisé.
"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code: int = 400
    code: str = "APP_ERROR"
    message: str = "Erreur applicative."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        fields: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.message
        self.code = code or self.code
        self.status_code = status_code or self.status_code
        self.fields = fields or {}
        super().__init__(self.message)


class ValidationError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"
    message = "Données invalides."


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    message = "Ressource introuvable."


class ForbiddenError(AppError):
    status_code = 403
    code = "FORBIDDEN"
    message = "Accès refusé."


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"
    message = "Conflit avec l'état actuel."


class NotApprovedError(AppError):
    status_code = 409
    code = "NOT_APPROVED"
    message = "Validation humaine requise avant cette action."


class BudgetExceededError(AppError):
    status_code = 402
    code = "BUDGET_EXCEEDED"
    message = "Budget LLM dépassé pour ce run ou ce mois."


class LLMUnavailableError(AppError):
    status_code = 503
    code = "LLM_UNAVAILABLE"
    message = "Fournisseur LLM indisponible."


class UnsupportedFormatError(AppError):
    status_code = 415
    code = "UNSUPPORTED_FORMAT"
    message = "Format de fichier non supporté (PDF ou DOCX attendu)."


class FileTooLargeError(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"
    message = "Fichier trop volumineux."
