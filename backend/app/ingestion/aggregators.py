"""Agrégateurs d'offres à API publique, sans compte ni e-mail.

Ces sources publiées volontairement sont interrogées automatiquement selon les
critères (mots-clés). Aucun scraping.

- Arbeitnow : https://www.arbeitnow.com/api/job-board-api
- Remotive  : https://remotive.com/api/remote-jobs
- Jobicy    : https://jobicy.com/api/v2/remote-jobs
- Himalayas : https://himalayas.app/jobs/api
"""

from __future__ import annotations

import logging
from datetime import date, datetime

import httpx

from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching import taxonomy
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob

logger = logging.getLogger(__name__)


def _matches(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    norm = taxonomy.normalize_text(text)
    return any(taxonomy.normalize_text(k) in norm for k in keywords if k)


def _date(value: object) -> date | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            return datetime.utcfromtimestamp(int(value)).date()
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")[:10]).date()
    except (ValueError, TypeError, OSError):
        return None


class ArbeitnowSource(JobSource):
    info = SourceInfo(key="arbeitnow", label="Arbeitnow", access="api", notes="API publique sans clé.")

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=30) as client:
            for page in range(1, 4):
                response = await client.get(
                    "https://www.arbeitnow.com/api/job-board-api", params={"page": page}
                )
                response.raise_for_status()
                rows = response.json().get("data", [])
                if not rows:
                    break
                for item in rows:
                    title = item.get("title", "")
                    desc = strip_html(item.get("description", ""))
                    if not _matches(f"{title} {desc}", query.keywords):
                        continue
                    jobs.append(
                        build_normalized_job(
                            source="arbeitnow",
                            source_url=item.get("url", ""),
                            external_id=str(item.get("slug")),
                            title=title,
                            company_name=item.get("company_name") or "Entreprise (Arbeitnow)",
                            description=desc,
                            city=item.get("location"),
                            published_at=_date(item.get("created_at")),
                        )
                    )
                    if len(jobs) >= query.limit:
                        return jobs
        return jobs[: query.limit]


class RemotiveSource(JobSource):
    info = SourceInfo(key="remotive", label="Remotive", access="api", notes="API publique sans clé.")

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        keyword = next((k for k in query.keywords if k), "")
        params = {"limit": max(1, min(query.limit, 50))}
        if keyword:
            params["search"] = keyword
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get("https://remotive.com/api/remote-jobs", params=params)
            response.raise_for_status()
            rows = response.json().get("jobs", [])
        jobs: list[NormalizedJob] = []
        for item in rows[: query.limit]:
            jobs.append(
                build_normalized_job(
                    source="remotive",
                    source_url=item.get("url", ""),
                    external_id=str(item.get("id")),
                    title=item.get("title", ""),
                    company_name=item.get("company_name") or "Entreprise (Remotive)",
                    description=strip_html(item.get("description", "")),
                    city=item.get("candidate_required_location"),
                    published_at=_date(item.get("publication_date")),
                )
            )
        return jobs


class JobicySource(JobSource):
    info = SourceInfo(key="jobicy", label="Jobicy", access="api", notes="API publique sans clé.")

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                "https://jobicy.com/api/v2/remote-jobs", params={"count": max(1, min(query.limit, 50))}
            )
            response.raise_for_status()
            rows = response.json().get("jobs", [])
        jobs: list[NormalizedJob] = []
        for item in rows:
            title = item.get("jobTitle", "")
            desc = strip_html(item.get("jobDescription", ""))
            if not _matches(f"{title} {desc}", query.keywords):
                continue
            jobs.append(
                build_normalized_job(
                    source="jobicy",
                    source_url=item.get("url", ""),
                    external_id=str(item.get("id")),
                    title=title,
                    company_name=item.get("companyName") or "Entreprise (Jobicy)",
                    description=desc,
                    city=item.get("jobGeo"),
                    published_at=_date(item.get("pubDate")),
                    salary_min=float(item["salaryMin"]) if item.get("salaryMin") else None,
                    salary_max=float(item["salaryMax"]) if item.get("salaryMax") else None,
                )
            )
            if len(jobs) >= query.limit:
                break
        return jobs[: query.limit]


class HimalayasSource(JobSource):
    info = SourceInfo(key="himalayas", label="Himalayas", access="api", notes="API publique sans clé.")

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                "https://himalayas.app/jobs/api", params={"limit": max(1, min(query.limit, 50))}
            )
            response.raise_for_status()
            rows = response.json().get("jobs", [])
        jobs: list[NormalizedJob] = []
        for item in rows:
            title = item.get("title", "")
            desc = strip_html(item.get("description", ""))
            if not _matches(f"{title} {desc}", query.keywords):
                continue
            location = item.get("locationRestrictions")
            city = ", ".join(location) if isinstance(location, list) else (location or "Remote")
            jobs.append(
                build_normalized_job(
                    source="himalayas",
                    source_url=item.get("applicationLink", ""),
                    external_id=str(item.get("guid")),
                    title=title,
                    company_name=item.get("companyName") or "Entreprise (Himalayas)",
                    description=desc,
                    city=city,
                    published_at=_date(item.get("pubDate")),
                    salary_min=float(item["minSalary"]) if item.get("minSalary") else None,
                    salary_max=float(item["maxSalary"]) if item.get("maxSalary") else None,
                )
            )
            if len(jobs) >= query.limit:
                break
        return jobs[: query.limit]
