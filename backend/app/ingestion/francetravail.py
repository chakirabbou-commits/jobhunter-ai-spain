"""Adaptateur France Travail — API officielle et gratuite.

Documentation : https://francetravail.io/data/api/offres-emploi
Flux :
1. POST https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=/partenaire
   (grant_type=client_credentials, scope="api_offresdemploiv2 o2dsoffre")
2. GET  https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search

Aucun contournement : on utilise l'API publique avec les clés de l'utilisateur.
"""

from __future__ import annotations

import logging
from datetime import date, datetime

import httpx

from app.core.config import settings
from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob

logger = logging.getLogger(__name__)

TOKEN_URL = (
    "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
)
SEARCH_URL = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
SCOPE = "api_offresdemploiv2 o2dsoffre"


class FranceTravailSource(JobSource):
    info = SourceInfo(
        key="francetravail",
        label="France Travail (API officielle)",
        access="api",
        requires_credentials=True,
        notes="Clés gratuites sur francetravail.io.",
    )

    def __init__(self, client_id: str | None = None, client_secret: str | None = None) -> None:
        self.client_id = client_id or settings.france_travail_client_id
        self.client_secret = client_secret or settings.france_travail_client_secret

    async def _token(self, client: httpx.AsyncClient) -> str:
        if not self.client_id or not self.client_secret:
            raise ValueError(
                "FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET manquants."
            )
        response = await client.post(
            TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": SCOPE,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        return response.json()["access_token"]

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        keywords = " ".join(query.keywords).strip()
        async with httpx.AsyncClient(timeout=30) as client:
            token = await self._token(client)
            params = {
                "motsCles": keywords or "comptable",
                "range": f"0-{max(0, min(query.limit, 150) - 1)}",
            }
            if query.city:
                params["commune"] = query.city
            response = await client.get(
                SEARCH_URL,
                params=params,
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
            response.raise_for_status()
            payload = response.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("resultats", [])[: query.limit]:
            place = item.get("lieuTravail") or {}
            company = (item.get("entreprise") or {}).get("nom") or "Entreprise (France Travail)"
            origin = (item.get("origineOffre") or {}).get("urlOrigine") or ""
            published = None
            created = item.get("dateCreation")
            if created:
                try:
                    published = datetime.fromisoformat(str(created)[:10]).date()
                except ValueError:
                    published = None
            jobs.append(
                build_normalized_job(
                    source="francetravail",
                    source_url=origin or f"https://candidat.francetravail.fr/offres/recherche/detail/{item.get('id')}",
                    external_id=str(item.get("id")),
                    title=item.get("intitule", ""),
                    company_name=company,
                    description=strip_html(item.get("description", "")),
                    city=place.get("libelle"),
                    published_at=published or date.today(),
                )
            )
        return jobs
