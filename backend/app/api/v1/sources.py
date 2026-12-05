"""Sources d'offres : catalogue et URLs de recherche assistée.

Aucune source « assisted » n'est visitée par la plateforme : l'utilisateur
ouvre l'URL dans son navigateur, puis colle l'annonce dans l'import assisté.
"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser
from app.ingestion.registry import SOURCE_CATALOG
from app.ingestion.urlbuilder import CATALOG, CATEGORY_ETT, build_search_urls

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("")
def list_sources(user: CurrentUser, category: str | None = None) -> dict:
    sources = SOURCE_CATALOG
    if category:
        sources = [item for item in sources if item.get("category") == category]
    return {
        "sources": sources,
        "count": len(sources),
        "policy": (
            "Seules les sources disposant d'une API publique/autorisée sont automatisées. "
            "Les plateformes fermées sont proposées en recherche assistée, sans contournement."
        ),
    }


@router.get("/agencies")
def list_agencies(user: CurrentUser) -> dict:
    """Agences d'intérim (ETT) proposées en recherche assistée."""
    agencies = [
        {"id": item["platform"], "label": item["label"], "note": item["note"]}
        for item in CATALOG
        if item["category"] == CATEGORY_ETT
    ]
    return {"agencies": agencies, "count": len(agencies)}


@router.get("/search-urls")
def search_urls(
    user: CurrentUser,
    q: str = Query("financial accountant", min_length=2, max_length=200),
    city: str | None = Query(None, max_length=120),
    category: str | None = Query(None, description="job_board | ett | gig | careers"),
    platforms: str | None = Query(
        None, description="Liste d'identifiants d'agences séparés par des virgules (ex: adecco,randstad)"
    ),
) -> dict:
    keywords = [part.strip() for part in q.split(",") if part.strip()]
    platform_list = [part.strip() for part in (platforms or "").split(",") if part.strip()]
    urls = build_search_urls(
        keywords or [q], city=city, category=category, platforms=platform_list or None
    )
    return {
        "keywords": keywords,
        "city": city,
        "category": category,
        "urls": [asdict(item) for item in urls],
    }
