"""Tests de l'adaptateur Adzuna (agrégateur, offres ETT incluses)."""

from __future__ import annotations

import asyncio

from app.ingestion.adzuna import AdzunaSource
from app.ingestion.base import SourceQuery

PAYLOAD = {
    "results": [
        {
            "id": "111",
            "title": "Contable - Agencia ETT",
            "description": "<p>Comptabilité générale. Français apprécié.</p>",
            "redirect_url": "https://www.adzuna.es/land/ad/111",
            "created": "2026-12-01T09:00:00Z",
            "company": {"display_name": "Adecco España"},
            "location": {"display_name": "Madrid, Comunidad de Madrid"},
            "contract_type": "contract",
            "salary_min": 24000,
            "salary_max": 30000,
            "salary_is_predicted": "0",
        },
        {
            "id": "222",
            "title": "Financial Accountant",
            "description": "IFRS reporting.",
            "redirect_url": "https://www.adzuna.es/land/ad/222",
            "created": "2026-11-28T09:00:00Z",
            "company": {"display_name": "Randstad"},
            "location": {"display_name": "Barcelona"},
            "salary_is_predicted": "1",
            "salary_min": 99999,
            "salary_max": 99999,
        },
    ]
}


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeClient:
    last_call: dict = {}

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self) -> "_FakeClient":
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def get(self, url: str, params: dict | None = None, headers: dict | None = None):
        _FakeClient.last_call = {"url": url, "params": params or {}}
        return _FakeResponse(PAYLOAD)


def test_adzuna_maps_offers(monkeypatch) -> None:
    monkeypatch.setattr("app.ingestion.adzuna.httpx.AsyncClient", _FakeClient)
    source = AdzunaSource(app_id="app-id", app_key="app-key", country="es")

    jobs = asyncio.run(
        source.fetch(SourceQuery(keywords=["Contable", "Financial Accountant"], city="Madrid", limit=10))
    )

    assert _FakeClient.last_call["url"].endswith("/es/search/1")
    params = _FakeClient.last_call["params"]
    assert params["app_id"] == "app-id"
    assert params["app_key"] == "app-key"
    assert "where" not in params  # recherche nationale ; le périmètre villes est filtré côté interface
    assert params["what"] in {"Contable", "Financial Accountant"}

    assert len(jobs) == 2
    first = jobs[0]
    assert first.source == "adzuna"
    assert first.title == "Contable - Agencia ETT"
    assert first.company_name == "Adecco España"
    assert first.source_url == "https://www.adzuna.es/land/ad/111"
    assert first.city == "Madrid, Comunidad de Madrid"
    assert first.salary_min == 24000
    assert first.salary_max == 30000

    # Le salaire prédit par Adzuna est ignoré (non fiable).
    assert jobs[1].salary_min is None
    assert jobs[1].salary_max is None


def test_adzuna_requires_keys(monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "adzuna_app_id", None)
    monkeypatch.setattr(settings, "adzuna_app_key", None)
    source = AdzunaSource()
    try:
        asyncio.run(source.fetch(SourceQuery(keywords=["Contable"])))
    except ValueError as exc:
        assert "ADZUNA_APP_ID" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("L'absence de clés Adzuna doit lever une erreur")
