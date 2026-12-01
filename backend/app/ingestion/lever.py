"""Adaptateur Lever (API publique de job board).

Endpoint documenté : GET https://api.lever.co/v0/postings/{company}?mode=json
"""

from __future__ import annotations

from datetime import date, datetime

import httpx

from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob


class LeverSource(JobSource):
    info = SourceInfo(
        key="lever",
        label="Lever (API publique)",
        access="api",
        notes="Postings publics, aucune authentification.",
    )

    def __init__(self, company: str, company_name: str | None = None) -> None:
        self.company = company
        self.company_name = company_name or company

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        url = f"https://api.lever.co/v0/postings/{self.company}?mode=json"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()

        jobs: list[NormalizedJob] = []
        for item in payload[: query.limit]:
            categories = item.get("categories") or {}
            created = item.get("createdAt")
            published = None
            if isinstance(created, (int, float)):
                published = datetime.utcfromtimestamp(created / 1000).date()
            jobs.append(
                build_normalized_job(
                    source="lever",
                    source_url=item.get("hostedUrl", ""),
                    external_id=item.get("id"),
                    title=item.get("text", ""),
                    company_name=self.company_name,
                    description=item.get("descriptionPlain") or strip_html(item.get("description", "")),
                    city=categories.get("location"),
                    published_at=published or date.today(),
                )
            )
        return jobs
