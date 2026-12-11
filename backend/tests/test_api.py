"""Tests d'intégration de l'API (auth, réglages, candidatures, RGPD)."""

from __future__ import annotations

import io
import uuid

from docx import Document
from sqlalchemy import select

from app.core.crypto import decrypt_secret, mask_secret
from app.db.models import (
    Company,
    CompanyEvidence,
    Job,
    JobMatch,
    Profile,
    ProviderSetting,
    User,
)
from app.matching.dedupe import description_hash


def _make_company(db, **overrides) -> Company:
    name = overrides.pop("name", "Iberia Solutions SL")
    company = Company(
        name=name,
        normalized_name=name.lower().replace(" ", "-"),
        city=overrides.pop("city", "Madrid"),
        country=overrides.pop("country", "ES"),
        **overrides,
    )
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def _make_job(db, **overrides) -> Job:
    description = overrides.pop(
        "description",
        "Contrôle de gestion, budgeting, SAP et Excel. Français apprécié.",
    )
    job = Job(
        source="manual",
        source_url=overrides.pop("source_url", "https://example.com/jobs/controller"),
        title=overrides.pop("title", "Contrôleur de gestion"),
        company_name_raw=overrides.pop("company_name_raw", "Iberia Solutions SL"),
        city=overrides.pop("city", "Madrid"),
        country=overrides.pop("country", "ES"),
        description=description,
        description_hash=description_hash(description),
        french_desired=overrides.pop("french_desired", True),
        language_of_posting=overrides.pop("language_of_posting", "fr"),
        **overrides,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def test_health_and_auth_required(client) -> None:
    assert client.get("/health").json()["status"] == "ok"

    unauthorized = client.get("/api/v1/jobs")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "AUTH_INVALID"


def test_register_login_me(client, user_credentials) -> None:
    registered = client.post("/api/v1/auth/register", json=user_credentials)
    assert registered.status_code == 201
    user_id = registered.json()["id"]

    duplicate = client.post("/api/v1/auth/register", json=user_credentials)
    assert duplicate.status_code == 409

    login = client.post(
        "/api/v1/auth/login",
        data={"username": user_credentials["email"], "password": user_credentials["password"]},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["id"] == user_id


def test_agent_settings_persist(client, auth_headers) -> None:
    initial = client.get("/api/v1/settings/agents", headers=auth_headers)
    assert initial.status_code == 200
    assert initial.json()["max_ats_cycles"] == 3
    assert initial.json()["llm_mode"] == "mock"

    updated = client.put(
        "/api/v1/settings/agents",
        headers=auth_headers,
        json={"max_ats_cycles": 2, "ats_target_score": 85, "max_jobs_per_run": 12},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["max_ats_cycles"] == 2
    assert updated.json()["ats_target_score"] == 85

    fetched = client.get("/api/v1/settings/agents", headers=auth_headers)
    assert fetched.json()["max_ats_cycles"] == 2
    assert fetched.json()["max_jobs_per_run"] == 12


def test_invalid_agent_setting_is_rejected(client, auth_headers) -> None:
    response = client.put(
        "/api/v1/settings/agents",
        headers=auth_headers,
        json={"max_ats_cycles": 99},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_llm_settings_store_encrypted_key(client, auth_headers, db) -> None:
    response = client.put(
        "/api/v1/settings/llm",
        headers=auth_headers,
        json={"api_key": "sk-test-1234567890", "monthly_budget_usd": 12},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["api_key_masked"] == mask_secret("sk-test-1234567890")
    assert "sk-test-1234567890" not in response.text
    assert body["is_active"] is True

    db.expire_all()
    row = db.query(ProviderSetting).first()
    assert row is not None and row.api_key_enc is not None
    assert decrypt_secret(row.api_key_enc) == "sk-test-1234567890"

    fetched = client.get("/api/v1/settings/llm", headers=auth_headers)
    assert fetched.json()["api_key_masked"] == mask_secret("sk-test-1234567890")


def test_llm_connection_test_in_mock_mode(client, auth_headers) -> None:
    response = client.post("/api/v1/settings/llm/test", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["provider"] == "mock"


def test_search_config_detail_roundtrip(client, auth_headers) -> None:
    created = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={"name": "Recherche test", "description": "Test", "criteria": {}},
    )
    assert created.status_code == 201, created.text
    config_id = created.json()["id"]
    assert created.json()["criteria"]["min_match_score"] == 65

    detail = client.get(f"/api/v1/search-configs/{config_id}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["criteria"]["cities"]
    assert detail.json()["current_version"] == 1

    updated = client.put(
        f"/api/v1/search-configs/{config_id}/criteria",
        headers=auth_headers,
        json={"criteria": {**detail.json()["criteria"], "min_match_score": 70}, "change_reason": "Test"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 2


def test_scoring_weights_update(client, auth_headers) -> None:
    payload = {
        "experience": 20,
        "skills": 30,
        "languages": 15,
        "software": 15,
        "seniority": 10,
        "sector": 10,
    }
    updated = client.put("/api/v1/scoring-weights", headers=auth_headers, json=payload)
    assert updated.status_code == 200, updated.text
    assert updated.json()["skills"] == 30

    fetched = client.get("/api/v1/scoring-weights", headers=auth_headers)
    assert fetched.json()["skills"] == 30


def test_sources_catalog_and_search_urls(client, auth_headers) -> None:
    catalog = client.get("/api/v1/sources", headers=auth_headers)
    assert catalog.status_code == 200
    keys = {item["key"] for item in catalog.json()["sources"]}
    assert {"greenhouse", "linkedin", "infojobs"} <= keys

    urls = client.get(
        "/api/v1/sources/search-urls?q=comptable&city=Madrid", headers=auth_headers
    )
    assert urls.status_code == 200
    platforms = {item["platform"] for item in urls.json()["urls"]}
    assert {"infojobs", "linkedin", "apec"} <= platforms
    linkedin = next(item for item in urls.json()["urls"] if item["platform"] == "linkedin")
    assert linkedin["access"] == "assisted"


def test_ett_agencies_are_configurable(client, auth_headers) -> None:
    agencies = client.get("/api/v1/sources/agencies", headers=auth_headers)
    assert agencies.status_code == 200, agencies.text
    ids = {item["id"] for item in agencies.json()["agencies"]}
    assert {"adecco", "randstad", "manpower", "eurofirms"} <= ids

    filtered = client.get(
        "/api/v1/sources/search-urls?q=comptable&category=ett&platforms=adecco,randstad",
        headers=auth_headers,
    )
    assert filtered.status_code == 200, filtered.text
    assert {item["platform"] for item in filtered.json()["urls"]} == {"adecco", "randstad"}
    assert all(item["access"] == "assisted" for item in filtered.json()["urls"])

    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={"name": "ETT", "criteria": {"agencies": ["adecco", "grupocrit"]}},
    )
    assert config.status_code == 201, config.text
    assert set(config.json()["criteria"]["agencies"]) == {"adecco", "grupocrit"}

    detail = client.get(f"/api/v1/search-configs/{config.json()['id']}", headers=auth_headers)
    assert set(detail.json()["criteria"]["agencies"]) == {"adecco", "grupocrit"}

    bad = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={"name": "ETT invalide", "criteria": {"agencies": ["agence-inconnue"]}},
    )
    assert bad.status_code == 422, bad.text


def test_application_flow_requires_human_approval(client, auth_headers, db) -> None:
    job = _make_job(db)

    created = client.post(
        "/api/v1/applications",
        headers=auth_headers,
        json={"job_id": str(job.id), "notes": "À valider"},
    )
    assert created.status_code == 201, created.text
    application = created.json()
    application_id = application["id"]
    assert application["status"] == "draft"
    assert application["approved_by_user"] is False

    blocked = client.post(
        f"/api/v1/applications/{application_id}/mark-sent", headers=auth_headers
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "NOT_APPROVED"

    approved = client.post(
        f"/api/v1/applications/{application_id}/approve", headers=auth_headers
    )
    assert approved.status_code == 200
    assert approved.json()["approved_by_user"] is True
    assert approved.json()["status"] == "ready"

    sent = client.post(f"/api/v1/applications/{application_id}/mark-sent", headers=auth_headers)
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "sent"
    assert sent.json()["applied_at"] is not None

    follow_up = client.post(
        f"/api/v1/applications/{application_id}/follow-up", headers=auth_headers
    )
    assert follow_up.status_code == 200, follow_up.text
    assert follow_up.json()["follow_up_due"] is True
    assert follow_up.json()["sent"] is False
    assert follow_up.json()["draft"]["draft_body"]

    event = client.post(
        f"/api/v1/applications/{application_id}/events",
        headers=auth_headers,
        json={"event_type": "interview", "payload": {"note": "Entretien le 12"}},
    )
    assert event.status_code == 200

    detail = client.get(f"/api/v1/applications/{application_id}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "interview"
    event_types = {item["event_type"] for item in detail.json()["events"]}
    assert {"created", "approved", "sent", "follow_up_drafted", "interview"} <= event_types

    stats = client.get("/api/v1/applications/stats", headers=auth_headers)
    assert stats.status_code == 200
    assert stats.json()["total"] == 1
    assert stats.json()["sent"] == 1
    assert stats.json()["responded"] == 1


def test_cannot_create_two_applications_for_same_job(client, auth_headers, db) -> None:
    job = _make_job(db)
    first = client.post(
        "/api/v1/applications", headers=auth_headers, json={"job_id": str(job.id)}
    )
    assert first.status_code == 201
    second = client.post(
        "/api/v1/applications", headers=auth_headers, json={"job_id": str(job.id)}
    )
    assert second.status_code == 409


def test_cv_upload_creates_profile(client, auth_headers) -> None:
    document = Document()
    document.add_paragraph("Camille Dupont")
    document.add_paragraph("camille.dupont@example.es | +34 600 123 456")
    document.add_paragraph("EXPERIENCE")
    document.add_paragraph("2018 - present")
    document.add_paragraph("Financial Accountant | Groupe Iberia | Madrid")
    document.add_paragraph("- Cloture mensuelle, comptes fournisseurs, SAP, Excel")
    document.add_paragraph("FORMATION")
    document.add_paragraph("Master Comptabilite | Universite de Madrid | 2016")
    document.add_paragraph("LANGUES")
    document.add_paragraph("Francais C1, Espagnol B2, Anglais B2")
    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)

    response = client.post(
        "/api/v1/cv/upload",
        headers=auth_headers,
        files={
            "file": (
                "cv.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["profile_id"]
    assert payload["structured"]["contact"]["email"] == "camille.dupont@example.es"

    profile = client.get("/api/v1/profile", headers=auth_headers)
    assert profile.status_code == 200
    assert profile.json()["original_cv_filename"] == "cv.docx"
    assert profile.json()["languages"]
    assert len(profile.json()["experiences"]) >= 1
    assert profile.json()["experiences"][0]["title"]
    assert len(profile.json()["education"]) >= 1
    assert profile.json()["education"][0]["degree"].startswith("Master")

    original = client.get(f"/api/v1/cv/original/{payload['profile_id']}", headers=auth_headers)
    assert original.status_code == 200
    assert len(original.content) > 1000


def test_job_import_and_dashboard(client, auth_headers) -> None:
    imported = client.post(
        "/api/v1/jobs/import",
        headers=auth_headers,
        json={
            "source": "manual",
            "source_url": "https://example.com/jobs/imported",
            "title": "Comptable",
            "company_name": "Test SL",
            "description": "Comptabilité générale et TVA.",
            "city": "Valencia",
        },
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["title"] == "Comptable"

    dashboard = client.get("/api/v1/stats/dashboard", headers=auth_headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["jobs_found"] >= 1


def test_jobs_follow_search_config_perimeter(client, auth_headers, db) -> None:
    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={
            "name": "Périmètre test",
            "criteria": {"cities": ["Madrid"], "countries": ["ES"]},
        },
    )
    assert config.status_code == 201, config.text
    config_id = config.json()["id"]

    _make_job(db, title="Madrid Accountant", city="Madrid", source_url="https://example.com/madrid")
    _make_job(
        db,
        title="Remote Accountant",
        city="Remote - Europe",
        source_url="https://example.com/remote",
        remote_type="remote",
    )
    _make_job(
        db,
        title="Berlin Accountant",
        city="Berlin, Germany",
        source_url="https://example.com/berlin",
    )

    response = client.get(f"/api/v1/jobs?config_id={config_id}", headers=auth_headers)
    assert response.status_code == 200, response.text
    titles = {item["title"] for item in response.json()}
    assert "Madrid Accountant" in titles
    assert "Remote Accountant" in titles
    assert "Berlin Accountant" not in titles

    only_madrid = client.get(
        f"/api/v1/jobs?config_id={config_id}&include_remote=false", headers=auth_headers
    )
    assert {item["title"] for item in only_madrid.json()} == {"Madrid Accountant"}

    all_cities = client.get(
        f"/api/v1/jobs?config_id={config_id}&cities=*", headers=auth_headers
    )
    assert {item["title"] for item in all_cities.json()} == {
        "Madrid Accountant",
        "Remote Accountant",
        "Berlin Accountant",
    }


def test_prepare_job_generates_cv_and_letter(client, auth_headers, db) -> None:
    document = Document()
    for line in [
        "Chakir Abbou",
        "chakir@example.es",
        "EXPERIENCE",
        "2018 - present",
        "Financial Accountant | Groupe Iberia | Madrid",
        "- Cloture mensuelle et comptes fournisseurs",
        "FORMATION",
        "Master Comptabilite | Universite de Madrid | 2016",
        "LANGUES",
        "Francais C1, Espagnol B2, Anglais B2",
    ]:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    uploaded = client.post(
        "/api/v1/cv/upload",
        headers=auth_headers,
        files={
            "file": (
                "cv.docx",
                buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert uploaded.status_code == 200, uploaded.text

    job = _make_job(
        db,
        title="Financial Accountant",
        company_name_raw="Groupe Iberia",
        city="Madrid",
        source_url="https://example.com/jobs/prepare",
        french_required=True,
        french_desired=True,
    )

    response = client.post(f"/api/v1/jobs/{job.id}/prepare", headers=auth_headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["score"] > 0
    kinds = {item["kind"] for item in payload["documents"]}
    formats = {item["format"] for item in payload["documents"]}
    languages = {item["language"] for item in payload["documents"]}
    assert "cv" in kinds
    assert "cover_letter" in kinds
    assert "pdf" in formats
    assert "docx" in formats
    assert languages == {"fr", "es", "en"}
    assert len([item for item in payload["documents"] if item["kind"] == "cover_letter"]) >= 3

    documents = client.get(
        f"/api/v1/documents?job_id={job.id}", headers=auth_headers
    )
    assert documents.status_code == 200
    assert len(documents.json()) >= 2


def test_companies_follow_search_config_perimeter(client, auth_headers, db) -> None:
    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={
            "name": "Périmètre entreprises",
            "criteria": {"cities": ["Madrid"], "countries": ["ES"]},
        },
    )
    config_id = config.json()["id"]

    madrid = _make_company(db, name="Madrid Finance SL", city="Madrid", country="ES")
    _make_company(db, name="Berlin Finance GmbH", city="Berlin", country="DE")

    response = client.get(f"/api/v1/companies?config_id={config_id}", headers=auth_headers)
    assert response.status_code == 200, response.text
    names = {item["name"] for item in response.json()}
    assert "Madrid Finance SL" in names
    assert "Berlin Finance GmbH" not in names

    # Une entreprise sans ville mais avec une offre à Madrid reste visible.
    blank = _make_company(db, name="Sans Ville SA", city=None, country="ES")
    job = _make_job(
        db,
        title="Accountant",
        company_name_raw=blank.name,
        city="Madrid",
        source_url="https://example.com/blank-company",
    )
    job.company_id = blank.id
    db.commit()

    response = client.get(f"/api/v1/companies?config_id={config_id}", headers=auth_headers)
    names = {item["name"] for item in response.json()}
    assert "Sans Ville SA" in names


def test_matches_follow_search_config_perimeter(
    client, auth_headers, db, user_credentials
) -> None:
    user = db.scalar(select(User).where(User.email == user_credentials["email"]))
    profile = Profile(user_id=user.id)
    db.add(profile)
    db.commit()
    db.refresh(profile)

    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={
            "name": "Périmètre matching",
            "criteria": {"cities": ["Madrid"], "countries": ["ES"]},
        },
    )
    assert config.status_code == 201, config.text
    config_id = uuid.UUID(config.json()["id"])

    madrid = _make_job(db, title="Madrid Accountant", city="Madrid")
    berlin = _make_job(
        db,
        title="Berlin Accountant",
        city="Berlin, Germany",
        source_url="https://example.com/berlin-match",
    )
    for job, score in ((madrid, 90), (berlin, 88)):
        db.add(
            JobMatch(
                job_id=job.id,
                profile_id=profile.id,
                search_config_id=config_id,
                score=score,
            )
        )
    db.commit()

    response = client.get(f"/api/v1/jobs/matches?min_score=0&config_id={config_id}", headers=auth_headers)
    assert response.status_code == 200, response.text
    titles = {item["job"]["title"] for item in response.json()}
    assert "Madrid Accountant" in titles
    assert "Berlin Accountant" not in titles


def test_company_evidence_rejects_placeholder_url(client, auth_headers, db) -> None:
    company = _make_company(db, name="Placeholder Test SL")

    rejected = client.post(
        f"/api/v1/companies/{company.id}/evidence",
        headers=auth_headers,
        json={
            "claim_type": "job_offer",
            "quote": "Français apprécié.",
            "source_url": "https://example.es/offres/financial-accountant-madrid",
        },
    )
    assert rejected.status_code == 422, rejected.text

    accepted = client.post(
        f"/api/v1/companies/{company.id}/evidence",
        headers=auth_headers,
        json={
            "claim_type": "job_offer",
            "quote": "Français apprécié.",
            "source_url": "https://n26.com/en-eu/careers/positions/8203962",
        },
    )
    assert accepted.status_code == 201, accepted.text

    # Une preuve de démo insérée directement reste masquée à l'affichage.
    db.add(
        CompanyEvidence(
            company_id=company.id,
            claim_type="job_offer",
            quote="Preuve de démonstration.",
            source_url="https://example.com/demo",
        )
    )
    db.commit()

    detail = client.get(f"/api/v1/companies/{company.id}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    urls = {item["source_url"] for item in detail.json()["evidence"]}
    assert "https://example.com/demo" not in urls
    assert "https://n26.com/en-eu/careers/positions/8203962" in urls


def test_matches_recompute_aligns_with_found_offers(
    client, auth_headers, db, user_credentials
) -> None:
    user = db.scalar(select(User).where(User.email == user_credentials["email"]))
    profile = Profile(
        user_id=user.id,
        skills={"accounting": ["month end close"], "finance": [], "audit_tax": [], "reporting": [], "other": []},
    )
    db.add(profile)
    db.commit()

    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={
            "name": "Recalcul matchs",
            "criteria": {"cities": ["Madrid"], "countries": ["ES"]},
        },
    )
    assert config.status_code == 201, config.text
    config_id = config.json()["id"]

    _make_job(db, title="Madrid Accountant", city="Madrid")
    _make_job(
        db,
        title="Berlin Accountant",
        city="Berlin, Germany",
        source_url="https://example.com/berlin-recompute",
    )

    # Aucun match n'existe encore : le recalcul les crée pour les offres trouvées.
    response = client.get(
        f"/api/v1/jobs/matches?min_score=0&recompute=true&config_id={config_id}",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    titles = {item["job"]["title"] for item in payload}
    assert "Madrid Accountant" in titles
    assert "Berlin Accountant" not in titles
    assert payload, "Le recalcul doit produire au moins un match"


def test_insights_skills_gap_and_interview(client, auth_headers, db, user_credentials) -> None:
    user = db.scalar(select(User).where(User.email == user_credentials["email"]))
    profile = Profile(
        user_id=user.id,
        skills={
            "accounting": ["month end close"],
            "finance": [],
            "audit_tax": [],
            "reporting": [],
            "other": [],
        },
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)

    config = client.post(
        "/api/v1/search-configs",
        headers=auth_headers,
        json={"name": "Compétences", "criteria": {}},
    )
    config_id = uuid.UUID(config.json()["id"])
    job = _make_job(db, title="Financial Controller", city="Madrid")
    db.add(
        JobMatch(
            job_id=job.id,
            profile_id=profile.id,
            search_config_id=config_id,
            score=80,
            matched_skills=["month end close"],
            missing_skills=["ifrs", "sap"],
        )
    )
    db.commit()

    gap = client.get(f"/api/v1/insights/skills-gap?config_id={config_id}", headers=auth_headers)
    assert gap.status_code == 200, gap.text
    payload = gap.json()
    assert payload["total_matches"] >= 1
    assert {"ifrs", "sap"} & {item["skill"] for item in payload["gaps"]}

    interview = client.post(f"/api/v1/jobs/{job.id}/interview", headers=auth_headers)
    assert interview.status_code == 200, interview.text
    questions = interview.json()["questions"]
    assert len(questions) >= 3
    assert all(item["question"] for item in questions)


def test_gdpr_export_and_delete(client, user_credentials) -> None:
    client.post("/api/v1/auth/register", json=user_credentials)
    login = client.post(
        "/api/v1/auth/login",
        data={"username": user_credentials["email"], "password": user_credentials["password"]},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    exported = client.get("/api/v1/me/export", headers=headers)
    assert exported.status_code == 200
    assert exported.json()["user"]["email"] == user_credentials["email"]

    deleted = client.delete("/api/v1/me", headers=headers)
    assert deleted.status_code == 204

    after = client.get("/api/v1/auth/me", headers=headers)
    assert after.status_code == 401