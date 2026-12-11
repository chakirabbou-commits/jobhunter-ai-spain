"""Tests des sources : catalogue réel, URLs assistées et filtrage des villes."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.agents.job_hunter import JobHunterAgent
from app.ingestion.real_sources import default_real_sources
from app.ingestion.registry import SOURCE_CATALOG, build_source
from app.ingestion.registry import SourceSpec
from app.ingestion.urlbuilder import CATALOG, build_search_urls
from app.schemas.agents import NormalizedJob
from app.schemas.criteria import SearchCriteria


def test_adzuna_is_an_automated_source() -> None:
    source = build_source(SourceSpec(kind="adzuna", identifier="es", company_name="Adzuna ES"))
    assert source is not None
    assert source.info.key == "adzuna"
    assert source.info.requires_credentials is True
    keys = {item["key"] for item in SOURCE_CATALOG}
    assert "adzuna" in keys


def test_criteria_accepts_adzuna_source() -> None:
    criteria = SearchCriteria(sources=[{"kind": "adzuna", "identifier": "es"}])
    assert criteria.sources[0]["kind"] == "adzuna"

    with pytest.raises(ValidationError):
        SearchCriteria(sources=[{"kind": "adzuna-inconnu", "identifier": "es"}])

REQUESTED_PLATFORMS = {
    "indeed",
    "linkedin",
    "infojobs",
    "jobtoday",
    "infoempleo",
    "milanuncios",
    "cornerjobs",
    "trovitjobs",
    "glassdoor",
    "adecco",
    "jobandtalent",
    "welcometothejungle",
    "rareroles",
    "stillhiring",
    "webel",
    "rev",
    "sideshift",
    "prolific",
    "transcribeme",
    "microworkers",
    "fedex",
    "ups",
}


def test_search_urls_cover_requested_platforms() -> None:
    urls = build_search_urls(["comptable"], city="Madrid")
    platforms = {item.platform for item in urls}
    missing = REQUESTED_PLATFORMS - platforms
    assert not missing, f"plateformes manquantes: {sorted(missing)}"


def test_search_urls_are_real_not_examples() -> None:
    urls = build_search_urls(["financial accountant"], city="Madrid")
    assert len(urls) == len(CATALOG)
    for item in urls:
        assert item.url.startswith("https://")
        assert "example." not in item.url
        assert "comptable" in item.url or "financial" in item.url or item.category in {"gig", "careers", "ett"}


def test_urls_are_filterable_by_category() -> None:
    gigs = build_search_urls(["transcription"], category="gig")
    assert gigs and all(item.category == "gig" for item in gigs)
    careers = build_search_urls(["data entry"], category="careers")
    assert {item.platform for item in careers} == {"fedex", "ups"}
    ett = build_search_urls(["comptable"], category="ett", platforms=["adecco", "randstad"])
    assert {item.platform for item in ett} == {"adecco", "randstad"}


def test_source_catalog_exposes_requested_platforms() -> None:
    keys = {item["key"] for item in SOURCE_CATALOG}
    assert {"greenhouse", "lever", "recruitee", "rss", "francetravail", "manual"} <= keys
    assert REQUESTED_PLATFORMS <= keys
    automated = {item["key"] for item in SOURCE_CATALOG if item["automated"]}
    assert automated == {
        "greenhouse",
        "lever",
        "recruitee",
        "rss",
        "francetravail",
        "adzuna",
        "arbeitnow",
        "remotive",
        "jobicy",
        "himalayas",
    }


def test_real_ats_catalog_is_usable() -> None:
    sources = default_real_sources()
    assert len(sources) >= 10
    criteria = SearchCriteria(sources=sources)
    assert len(criteria.sources) == len(sources)
    assert all(
        item["kind"] in {"greenhouse", "rss", "adzuna", "arbeitnow", "remotive", "jobicy", "himalayas"}
        for item in criteria.sources
    )

    specs = [SourceSpec(kind="francetravail")]
    assert build_source(specs[0]) is not None


def test_francetravail_source_needs_no_identifier() -> None:
    criteria = SearchCriteria(sources=[{"kind": "francetravail"}])
    assert criteria.sources[0]["kind"] == "francetravail"


def test_unknown_source_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SearchCriteria(sources=[{"kind": "linkedin", "identifier": "x"}])


def _job(**overrides) -> NormalizedJob:
    base = {
        "source": "greenhouse",
        "source_url": "https://boards.greenhouse.io/acme/jobs/1",
        "title": "Financial Accountant",
        "company_name": "Acme",
        "description": "Comptabilité générale avec SAP.",
        "city": "Berlin, Germany",
        "country": "DE",
    }
    base.update(overrides)
    return NormalizedJob.model_validate(base)


def test_remote_job_is_accepted_even_outside_target_cities() -> None:
    job = _job(remote_type="remote")
    reason = JobHunterAgent._reject_reason(
        job, SearchCriteria(), date.today(), set(), {"madrid", "barcelona"}
    )
    assert reason is None


def test_spanish_city_is_matched_fuzzily() -> None:
    job = _job(city="Barcelona, Spain", country="ES")
    reason = JobHunterAgent._reject_reason(
        job, SearchCriteria(), date.today(), set(), {"madrid", "barcelona"}
    )
    assert reason is None


def test_other_city_still_rejected() -> None:
    job = _job(city="Berlin, Germany", country="ES")
    reason = JobHunterAgent._reject_reason(
        job, SearchCriteria(), date.today(), set(), {"madrid", "barcelona"}
    )
    assert reason is not None and "ville hors périmètre" in reason


def test_non_finance_job_is_rejected() -> None:
    job = _job(
        title="Freelance Copywriter",
        description="Write blog posts and newsletters.",
        skills=[],
        software=[],
        city=None,
        country="ES",
        remote_type="remote",
    )
    reason = JobHunterAgent._reject_reason(
        job, SearchCriteria(), date.today(), set(), {"madrid"}
    )
    assert reason is not None and "métier" in reason


def test_finance_job_is_accepted() -> None:
    job = _job(
        title="Accounts Payable Specialist",
        description="Invoice processing and vendor reconciliation.",
        skills=["accounts payable"],
        city=None,
        country="ES",
        remote_type="remote",
    )
    reason = JobHunterAgent._reject_reason(
        job, SearchCriteria(), date.today(), set(), {"madrid"}
    )
    assert reason is None


def test_sales_and_engineering_titles_are_rejected() -> None:
    for title in (
        "Commercial Account Executive",
        "Backend Engineer (Python)",
        "Senior Account Manager",
        "Customer Service Representative",
    ):
        job = _job(
            title=title,
            description="Role with billing and reporting responsibilities.",
            skills=["billing"],
            city=None,
            country="ES",
            remote_type="remote",
        )
        reason = JobHunterAgent._reject_reason(
            job, SearchCriteria(), date.today(), set(), {"madrid"}
        )
        assert reason is not None, title
        assert "métier" in reason