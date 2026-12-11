"""Adaptateur Adzuna — API officielle d'agrégation d'offres.

Adzuna indexe des offres provenant de nombreuses sources, dont des agences
d'intérim (ETT) et des job boards espagnols. On interroge donc la vraie API
publique avec les clés de l'utilisateur (aucun scraping).

Documentation : https://developer.adzuna.com/
Endpoint : GET https://api.adzuna.com/v1/api/jobs/{country}/search/{page}
    ?app_id=...&app_key=...&what=...&where=...&results_per_page=...&content-type=application/json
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

API_BASE = "https://api.adzuna.com/v1/api/jobs"
PER_PAGE = 50
MAX_PAGES = 4


class AdzunaSource(JobSource):
    info = SourceInfo(
        key="adzuna",
        label="Adzuna (agrégateur — offres ETT incluses)",
        access="api",
        requires_credentials=True,
        notes="Clés gratuites sur developer.adzuna.com (App ID + App Key).",
    )

    def __init__(
        self,
        app_id: str | None = None,
        app_key: str | None = None,
        country: str | None = None,
        company_name: str | None = None,
    ) -> None:
        self.app_id = app_id or settings.adzuna_app_id
        self.app_key = app_key or settings.adzuna_app_key
        self.country = (country or settings.adzuna_country or "es").lower()
        self.company_name = company_name

    def _to_job(self, item: dict) -> NormalizedJob:
        company = (item.get("company") or {}).get("display_name")
        location = (item.get("location") or {}).get("display_name")
        published: date | None = None
        created = item.get("created")
        if created:
            try:
                published = datetime.fromisoformat(str(created).replace("Z", "+00:00")[:10]).date()
            except ValueError:
                published = None

        predicted = str(item.get("salary_is_predicted", "0")) == "1"
        salary_min = None if predicted else item.get("salary_min")
        salary_max = None if predicted else item.get("salary_max")

        return build_normalized_job(
            source="adzuna",
            source_url=item.get("redirect_url", ""),
            external_id=str(item.get("id")),
            title=item.get("title", ""),
            company_name=company or self.company_name or "Entreprise (Adzuna)",
            description=strip_html(item.get("description", "")),
            city=location,
            published_at=published,
            salary_min=float(salary_min) if salary_min else None,
            salary_max=float(salary_max) if salary_max else None,
            contract_type=item.get("contract_type"),
        )

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        if not self.app_id or not self.app_key:
            raise ValueError(
                "ADZUNA_APP_ID / ADZUNA_APP_KEY manquants (clés gratuites sur developer.adzuna.com)."
            )
        keywords = [k for k in query.keywords if k][:6] or ["comptable"]
        country = (query.country or self.country).lower()
        target = max(1, min(query.limit, PER_PAGE * MAX_PAGES))
        per_keyword = max(10, target // len(keywords))

        seen: set[str] = set()
        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=30) as client:
            for keyword in keywords:
                for page in range(1, MAX_PAGES + 1):
                    params = {
                        "app_id": self.app_id,
                        "app_key": self.app_key,
                        "results_per_page": min(PER_PAGE, per_keyword),
                        "what": keyword,
                        "content-type": "application/json",
                        "sort_by": "date",
                    }
                    response = await client.get(
                        f"{API_BASE}/{country}/search/{page}",
                        params=params,
                        headers={"Accept": "application/json"},
                    )
                    response.raise_for_status()
                    results = response.json().get("results", [])
                    if not results:
                        break
                    added = 0
                    for item in results:
                        job_id = str(item.get("id"))
                        if job_id in seen:
                            continue
                        seen.add(job_id)
                        jobs.append(self._to_job(item))
                        added += 1
                    if len(results) < params["results_per_page"] or added == 0:
                        break
                if len(jobs) >= target:
                    break
        return jobs[:target]
