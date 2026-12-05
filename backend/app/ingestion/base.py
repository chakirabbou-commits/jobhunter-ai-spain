"""Contrat commun des sources d'offres autorisées."""

from __future__ import annotations

import html
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.schemas.agents import NormalizedJob


@dataclass
class SourceQuery:
    keywords: list[str] = field(default_factory=list)
    city: str | None = None
    country: str | None = None
    limit: int = 50


@dataclass
class SourceInfo:
    key: str
    label: str
    access: str  # "api" | "rss" | "assisted" | "manual"
    requires_credentials: bool = False
    notes: str = ""


class JobSource(ABC):
    info: SourceInfo

    @abstractmethod
    async def fetch(self, query: SourceQuery) -> list[NormalizedJob]:
        ...


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</li>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()
