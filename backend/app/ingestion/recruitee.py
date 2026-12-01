"""Adaptateur Recruitee (API publique)."""

from __future__ import annotations

import httpx

from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob


class RecruiteeSource(JobSource):
    info = SourceInfo(
        key="recruitee",
        label="Recruitee (API publique)",
        access="api",
        notes="Endpoint /api/offers/ public.",
    )

    def __init__(self, company: str, company_name: str | None = None) -> None:
        self.company = company
        self.company_name = company_name or company

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        url = f"https://{self.company}.recruitee.com/api/offers/"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()

        jobs: list[NormalizedJob] = []
        for item in payload.get("offers", [])[: query.limit]:
            jobs.append(
                build_normalized_job(
                    source="recruitee",
                    source_url=item.get("careers_url") or item.get("url") or "",
                    external_id=str(item.get("id")),
                    title=item.get("title", ""),
                    company_name=self.company_name,
                    description=strip_html(item.get("description", "")),
                    city=item.get("city"),
                )
            )
        return jobs
