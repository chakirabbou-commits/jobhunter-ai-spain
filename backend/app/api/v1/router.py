"""Agrégation des routeurs de l'API v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    applications,
    auth,
    companies,
    criteria,
    cv,
    documents,
    insights,
    jobs,
    profile,
    runs,
    settings as settings_routes,
    sources,
    stats,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(auth.me_router)
api_router.include_router(profile.router)
api_router.include_router(cv.router)
api_router.include_router(criteria.router)
api_router.include_router(companies.router)
api_router.include_router(jobs.router)
api_router.include_router(runs.router)
api_router.include_router(documents.router)
api_router.include_router(applications.router)
api_router.include_router(settings_routes.router)
api_router.include_router(stats.router)
api_router.include_router(sources.router)
api_router.include_router(insights.router)
