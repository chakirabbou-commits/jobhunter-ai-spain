"""Adaptateur Greenhouse (API publique de job board).

Endpoint documenté : GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true
Aucune authentification requise pour les boards publics.
"""

from __future__ import annotations

import logging

import httpx

from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob

logger = logging.getLogger(__name__)


class GreenhouseSource(JobSource):
    info = SourceInfo(
        key="greenhouse",
        label="Greenhouse (API publique)",
        access="api",
        notes="Boards publics, aucune authentification.",
    )

    def __init__(self, board: str, company_name: str | None = None) -> None:
        self.board = board
        self.company_name = company_name or board

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{self.board}/jobs?content=true"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("jobs", [])[: query.limit]:
            jobs.append(
                build_normalized_job(
                    source="greenhouse",
                    source_url=item.get("absolute_url", ""),
                    external_id=str(item.get("id")),
                    title=item.get("title", ""),
                    company_name=self.company_name,
                    description=strip_html(item.get("content", "")),
                    city=(item.get("location") or {}).get("name"),
                )
            )
        return jobs
