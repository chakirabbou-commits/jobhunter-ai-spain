"""Catalogue de sources réelles, publiques et autorisées.

Objectif : des résultats réels sans scraping. Toutes les sources listées ici
sont soit des API publiques d'ATS, soit des flux RSS publiés volontairement.

- Greenhouse : `https://boards-api.greenhouse.io/v1/boards/{token}/jobs`
- Lever : `https://api.lever.co/v0/postings/{token}?mode=json`
- Recruitee : `https://{token}.recruitee.com/api/offers/`

Les tokens Greenhouse ci-dessous ont été vérifiés (HTTP 200). Ils correspondent
à des entreprises qui recrutent des profils finance / accounting / operations,
souvent en remote depuis l'Europe.
"""

from __future__ import annotations

from app.ingestion.registry import SourceSpec

GREENHOUSE_BOARDS: list[tuple[str, str]] = [
    ("n26", "N26"),
    ("sumup", "SumUp"),
    ("wise", "Wise"),
    ("adyen", "Adyen"),
    ("affirm", "Affirm"),
    ("trustpilot", "Trustpilot"),
    ("cloudflare", "Cloudflare"),
    ("gitlab", "GitLab"),
    ("contentful", "Contentful"),
    ("typeform", "Typeform"),
    ("alphasights", "AlphaSights"),
]

RSS_FEEDS: list[tuple[str, str]] = [
    ("https://remotive.com/remote-jobs/finance/feed", "Remotive — Finance"),
    ("https://weworkremotely.com/categories/remote-finance-jobs.rss", "We Work Remotely — Finance"),
]


def default_real_sources() -> list[dict]:
    """Sources à écrire dans les critères de recherche (JSON sérialisable)."""
    sources: list[dict] = []
    for token, company in GREENHOUSE_BOARDS:
        sources.append({"kind": "greenhouse", "identifier": token, "company_name": company})
    for url, company in RSS_FEEDS:
        sources.append({"kind": "rss", "identifier": url, "company_name": company})
    # Agrégateur : offres d'agences d'intérim (ETT) et de job boards espagnols.
    # Nécessite ADZUNA_APP_ID / ADZUNA_APP_KEY (clés gratuites).
    sources.append({"kind": "adzuna", "identifier": "es", "company_name": "Adzuna ES"})
    # Agrégateurs publics sans clé (recherche automatique multi-sites).
    for kind, label in (
        ("arbeitnow", "Arbeitnow"),
        ("remotive", "Remotive"),
        ("jobicy", "Jobicy"),
        ("himalayas", "Himalayas"),
    ):
        sources.append({"kind": kind, "identifier": "", "company_name": label})
    return sources


def build_specs(sources: list[dict] | None = None) -> list[SourceSpec]:
    items = sources if sources is not None else default_real_sources()
    return [
        SourceSpec(
            kind=str(item["kind"]),
            identifier=str(item.get("identifier", "")),
            company_name=item.get("company_name"),
        )
        for item in items
    ]
