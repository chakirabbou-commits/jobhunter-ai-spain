"""Adaptateur RSS (flux publics d'offres d'emploi)."""

from __future__ import annotations

import asyncio
from datetime import date

import feedparser

from app.ingestion.base import JobSource, SourceInfo, SourceQuery, strip_html
from app.matching.normalize import build_normalized_job
from app.schemas.agents import NormalizedJob


class RssSource(JobSource):
    info = SourceInfo(
        key="rss",
        label="Flux RSS public",
        access="rss",
        notes="Respecte les flux fournis volontairement par l'éditeur.",
    )

    def __init__(self, feed_url: str, company_name: str = "Entreprise (RSS)") -> None:
        self.feed_url = feed_url
        self.company_name = company_name

    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        parsed = await asyncio.to_thread(feedparser.parse, self.feed_url)
        jobs: list[NormalizedJob] = []
        for entry in parsed.entries[: query.limit]:
            link = getattr(entry, "link", "") or ""
            title = getattr(entry, "title", "") or ""
            summary = getattr(entry, "summary", "") or ""
            published = None
            if getattr(entry, "published_parsed", None):
                published = date(*entry.published_parsed[:3])
            jobs.append(
                build_normalized_job(
                    source="rss",
                    source_url=link,
                    external_id=getattr(entry, "id", None),
                    title=title,
                    company_name=self.company_name,
                    description=strip_html(summary),
                    published_at=published,
                )
            )
        return jobs
