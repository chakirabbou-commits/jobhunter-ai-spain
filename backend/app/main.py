"""Point d'entrée FastAPI — JOBHUNTER AI SPAIN."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import AppError
from app.db.session import init_db

logger = logging.getLogger(__name__)

HTTP_CODES = {
    401: "AUTH_INVALID",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.ensure_dirs()
    if not settings.is_production:
        # Développement/tests : création immédiate. En production, Alembic.
        init_db()
    logger.info(
        "Démarrage %s (env=%s, llm=%s, db=%s)",
        settings.app_name,
        settings.app_env,
        settings.llm_mode,
        "sqlite" if settings.is_sqlite else "postgresql",
    )
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Plateforme multi-agents de recherche d'emploi en finance/comptabilité en Espagne. "
            "Aucune candidature n'est envoyée automatiquement : validation humaine obligatoire."
        ),
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code, "fields": exc.fields},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
            fields[location or "body"] = str(error.get("msg", "Valeur invalide"))
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Données invalides.",
                "code": "VALIDATION_ERROR",
                "fields": fields,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": str(exc.detail),
                "code": HTTP_CODES.get(exc.status_code, "HTTP_ERROR"),
                "fields": {},
            },
            headers=getattr(exc, "headers", None),
        )

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["health"])
    def health() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "env": settings.app_env,
            "llm_mode": settings.llm_mode,
            "database": "sqlite" if settings.is_sqlite else "postgresql",
        }

    @app.get("/", tags=["health"])
    def root() -> dict:
        return {
            "app": settings.app_name,
            "version": "1.0.0",
            "docs": "/docs" if not settings.is_production else None,
            "api": "/api/v1",
        }

    return app


app = create_app()
