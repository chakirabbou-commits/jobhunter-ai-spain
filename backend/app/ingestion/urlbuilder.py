"""Constructeur d'URL de recherche — alternative légale au scraping.

La plateforme ne visite pas ces URLs : elle les fournit à l'utilisateur, qui
ouvre la page dans son navigateur, puis colle l'annonce dans l'import assisté.
Les URLs sont de vraies pages de recherche (paramètre de requête), pas des
exemples inventés.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus

CATEGORY_JOB_BOARD = "job_board"
CATEGORY_GIG = "gig"
CATEGORY_CAREERS = "careers"
CATEGORY_ETT = "ett"

# Agences d'intérim espagnoles (Empresas de Trabajo Temporal — ETT).
# Aucune n'expose d'API/RSS public : on fournit donc la vraie page de recherche
# de chaque agence (recherche assistée, sans scraping). URLs vérifiées (HTTP 200
# ou 403/429 = existence confirmée, blocage anti-robot côté site).
ETT_AGENCIES: list[tuple[str, str, str]] = [
    ("adecco", "Adecco España", "https://www.adecco.es/ofertas-trabajo?keyword={q}"),
    ("randstad", "Randstad España", "https://www.randstad.es/ofertas-empleo/"),
    ("manpower", "Manpower España", "https://www.manpower.es/"),
    ("eurofirms", "Eurofirms", "https://www.eurofirms.es/es/ofertas-de-empleo?keyword={q}"),
    ("nortempo", "Nortempo", "https://www.nortempo.com/es/ofertas-de-empleo"),
    ("synergie", "Synergie España", "https://www.synergie.es/"),
    ("giggroup", "Gi Group España", "https://www.gigroup.es/ofertas-de-empleo?keyword={q}"),
    ("grupocrit", "Grupo Crit", "https://www.grupocrit.com/ofertas-empleo"),
    ("iman", "IMAN Temporing", "https://www.imancorp.es/"),
    ("grupoalliance", "Grupo Alliance", "https://www.grupoalliance.com/ofertas-de-empleo"),
    ("jobandtalent", "Job&Talent", "https://www.jobandtalent.com/es"),
    ("ras", "RAS España", "https://www.ras.es/"),
    ("temporing", "Temporing", "https://www.temporing.es/"),
]

ETT_AGENCY_IDS: list[str] = [platform for platform, _, _ in ETT_AGENCIES]
ETT_AGENCY_LABELS: dict[str, str] = {platform: label for platform, label, _ in ETT_AGENCIES}


@dataclass
class SearchUrl:
    platform: str
    label: str
    url: str
    access: str
    category: str
    note: str


def _template(platform: str, label: str, template: str, access: str, category: str, note: str) -> dict:
    return {
        "platform": platform,
        "label": label,
        "template": template,
        "access": access,
        "category": category,
        "note": note,
    }


# `{q}` = mots-clés encodés, `{q_city}` = mots-clés + ville, `{city}` = ville seule.
CATALOG: list[dict] = [
    # ---- Grandes plateformes d'emploi -----------------------------------
    _template(
        "infojobs", "InfoJobs",
        "https://www.infojobs.net/jobsearch/search-results/list.xhtml?keyword={q_city}",
        "assisted", CATEGORY_JOB_BOARD, "API sur contrat partenaire ; sinon capture assistée.",
    ),
    _template(
        "linkedin", "LinkedIn Jobs",
        "https://www.linkedin.com/jobs/search/?keywords={q}&location={city}",
        "assisted", CATEGORY_JOB_BOARD, "API partenaires uniquement ; aucune automatisation.",
    ),
    _template(
        "indeed", "Indeed España",
        "https://es.indeed.com/jobs?q={q}&l={city}",
        "assisted", CATEGORY_JOB_BOARD, "API Indeed Publisher sur contrat.",
    ),
    _template(
        "glassdoor", "Glassdoor España",
        "https://www.glassdoor.es/Empleo/empleos.htm?sc.keyword={q}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'accès libre automatisé.",
    ),
    _template(
        "infoempleo", "Infoempleo",
        "https://www.infoempleo.com/ofertas-trabajo/?q={q_city}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "jobtoday", "JobToday",
        "https://jobtoday.com/es/search?query={q}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "jobandtalent", "Jobandtalent",
        "https://www.jobandtalent.com/es/empleos?query={q_city}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "welcometothejungle", "Welcome to the Jungle",
        "https://www.welcometothejungle.com/es/jobs?query={q}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "milanuncios", "Milanuncios (emploi)",
        "https://www.milanuncios.com/ofertas-de-empleo/?s={q}",
        "assisted", CATEGORY_JOB_BOARD, "Petites annonces ; pas d'API.",
    ),
    _template(
        "cornerjobs", "CornerJob",
        "https://www.cornerjobs.es/empleos?q={q_city}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "trovitjobs", "Trovit Empleo",
        "https://empleo.trovit.es/empleo?q={q}",
        "assisted", CATEGORY_JOB_BOARD, "Méta-moteur ; redirige vers l'annonce d'origine.",
    ),
    _template(
        "trabajos", "Trabajos.com",
        "https://www.trabajos.com/ofertas-trabajo/?q={q_city}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "tecnoempleo", "Tecnoempleo",
        "https://www.tecnoempleo.com/busqueda-empleo.php?te={q}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'API publique.",
    ),
    _template(
        "monster", "Monster",
        "https://www.monster.es/trabajo/buscar/?q={q}&where={city}",
        "assisted", CATEGORY_JOB_BOARD, "Pas d'accès libre.",
    ),
    _template(
        "webel", "WeBel",
        "https://webel.es/empleos?query={q}",
        "assisted", CATEGORY_JOB_BOARD, "Plateforme locale ; pas d'API publique.",
    ),
    _template(
        "rareroles", "RareRoles",
        "https://www.rareroles.com/jobs?query={q}",
        "assisted", CATEGORY_JOB_BOARD, "Niche remote/tech ; pas d'API.",
    ),
    _template(
        "stillhiring", "StillHiring.today",
        "https://stillhiring.today/jobs?q={q}",
        "assisted", CATEGORY_JOB_BOARD, "Agrégateur d'entreprises qui recrutent.",
    ),
    _template(
        "eures", "EURES (UE)",
        "https://eures.europa.eu/index_en?keywords={q}",
        "assisted", CATEGORY_JOB_BOARD, "Portail public européen.",
    ),
    _template(
        "apec", "APEC",
        "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles={q}",
        "api", CATEGORY_JOB_BOARD, "API officielle sur demande (clés requises).",
    ),
    _template(
        "francetravail", "France Travail",
        "https://candidat.francetravail.fr/offres/recherche?motsCles={q}",
        "api", CATEGORY_JOB_BOARD, "API officielle gratuite (FRANCE_TRAVAIL_CLIENT_ID/SECRET).",
    ),
    # ---- Plateformes de missions / micro-travail ------------------------
    _template(
        "rev", "Rev.com (freelance)",
        "https://www.rev.com/freelancers",
        "assisted", CATEGORY_GIG, "Transcription/traduction freelance ; inscription directe.",
    ),
    _template(
        "transcribeme", "TranscribeMe",
        "https://www.transcribeme.com/apply/",
        "assisted", CATEGORY_GIG, "Transcription freelance ; test d'entrée.",
    ),
    _template(
        "prolific", "Prolific",
        "https://www.prolific.com/participants",
        "assisted", CATEGORY_GIG, "Études rémunérées ; inscription et éligibilité.",
    ),
    _template(
        "microworkers", "Microworkers",
        "https://www.microworkers.com/",
        "assisted", CATEGORY_GIG, "Micro-tâches ; inscription directe.",
    ),
    _template(
        "sideshift", "SideShift",
        "https://app.sideshift.app/",
        "assisted", CATEGORY_GIG, "Missions courtes ; application mobile/web.",
    ),
    # ---- Pages carrières d'entreprises ---------------------------------
    _template(
        "fedex", "FedEx Careers (data entry)",
        "https://careers.fedex.com/fedex/search/?q=data%20entry",
        "assisted", CATEGORY_CAREERS, "Page carrières officielle ; recherche 'data entry'.",
    ),
    _template(
        "ups", "UPS Jobs (data entry)",
        "https://www.jobs-ups.com/search/?q=data%20entry",
        "assisted", CATEGORY_CAREERS, "Page carrières officielle ; recherche 'data entry'.",
    ),
]

# ---- Agences d'intérim (ETT) ----------------------------------------
CATALOG.extend(
    _template(
        platform,
        label,
        url,
        "assisted",
        CATEGORY_ETT,
        "Agence d'intérim (ETT) — page de recherche officielle, import assisté.",
    )
    for platform, label, url in ETT_AGENCIES
)


def build_search_urls(
    keywords: list[str],
    city: str | None = None,
    category: str | None = None,
    platforms: list[str] | None = None,
) -> list[SearchUrl]:
    q = " ".join(keywords).strip() or "financial accountant"
    q_enc = quote_plus(q)
    q_city = quote_plus(f"{q} {city}" if city else q)
    city_enc = quote_plus(city or "España")

    allowed = {p.strip().lower() for p in platforms} if platforms else None
    urls: list[SearchUrl] = []
    for item in CATALOG:
        if category and item["category"] != category:
            continue
        if allowed is not None and item["platform"].lower() not in allowed:
            continue
        urls.append(
            SearchUrl(
                platform=item["platform"],
                label=item["label"],
                url=item["template"].format(q=q_enc, q_city=q_city, city=city_enc),
                access=item["access"],
                category=item["category"],
                note=item["note"],
            )
        )
    return urls
