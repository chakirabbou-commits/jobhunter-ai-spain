# Modèle de données PostgreSQL — JOBHUNTER AI SPAIN

> Phase 2 — schéma cible v1.0
> Extension requise : `pgvector` (recherche sémantique)
> Tous les identifiants sont des `uuid` générés en base (`gen_random_uuid()`).
> Toutes les dates sont `timestamptz` en UTC.

---

## 1. Vue d'ensemble des relations

```mermaid
erDiagram
    USERS ||--o{ PROFILES : owns
    USERS ||--o{ SEARCH_CONFIGS : owns
    USERS ||--o{ SCORING_WEIGHTS : has
    USERS ||--o{ DOCUMENTS : owns
    USERS ||--o{ APPLICATIONS : owns
    USERS ||--o{ PROVIDER_SETTINGS : configures

    SEARCH_CONFIGS ||--o{ CRITERIA_VERSIONS : versioned_by
    SEARCH_CONFIGS ||--o{ AGENT_RUNS : triggers

    COMPANIES ||--o{ COMPANY_EVIDENCE : proven_by
    COMPANIES ||--o{ JOBS : publishes

    PROFILES ||--o{ JOB_MATCHES : scored_in
    JOBS ||--o{ JOB_MATCHES : scored_in
    SEARCH_CONFIGS ||--o{ JOB_MATCHES : filtered_by

    JOBS ||--o{ DOCUMENTS : targets
    DOCUMENTS ||--o{ ATS_EVALUATIONS : evaluated_by
    DOCUMENTS ||--o{ DOCUMENTS : parent_of

    JOBS ||--o{ APPLICATIONS : applied_to
    DOCUMENTS ||--o{ APPLICATIONS : attached_to
    APPLICATIONS ||--o{ APPLICATION_EVENTS : logs

    AGENT_RUNS ||--o{ AGENT_STEPS : contains
```

---

## 2. Types énumérés

```sql
CREATE TYPE app_env            AS ENUM ('development','test','staging','production');
CREATE TYPE evidence_status    AS ENUM ('verified','inferred','unverified');
CREATE TYPE job_status         AS ENUM ('discovered','verified','expired','duplicate','matched','shortlisted','rejected','archived');
CREATE TYPE match_recommendation AS ENUM ('strong_apply','apply','consider','skip');
CREATE TYPE document_kind      AS ENUM ('cv','cover_letter');
CREATE TYPE document_format    AS ENUM ('docx','pdf','txt');
CREATE TYPE application_status AS ENUM ('draft','ready','sent','acknowledged','interview','offer','rejected','withdrawn','no_response');
CREATE TYPE run_status         AS ENUM ('pending','running','succeeded','failed','cancelled','budget_exceeded');
CREATE TYPE step_status        AS ENUM ('pending','running','succeeded','failed','skipped');
CREATE TYPE agent_name         AS ENUM (
  'cv_analyst','profile_manager','company_hunter','job_hunter','job_matcher',
  'cv_optimizer','ats_evaluator','cover_letter','quality_controller','application_manager');
CREATE TYPE remote_type        AS ENUM ('onsite','hybrid','remote');
CREATE TYPE language_level     AS ENUM ('A1','A2','B1','B2','C1','C2','native');
```

---

## 3. Identité et profil

```sql
CREATE TABLE users (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email             citext UNIQUE NOT NULL,
    password_hash     text NOT NULL,                 -- Argon2id
    full_name         text,
    locale            text NOT NULL DEFAULT 'fr',
    is_active         boolean NOT NULL DEFAULT true,
    is_admin          boolean NOT NULL DEFAULT false,
    agent_settings    jsonb NOT NULL DEFAULT '{}'::jsonb,  -- seuils agents par utilisateur
    last_login_at     timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    deleted_at        timestamptz                    -- soft delete RGPD
);

CREATE TABLE profiles (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id               uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    version               integer NOT NULL DEFAULT 1,
    is_active             boolean NOT NULL DEFAULT true,
    headline              text,
    summary               text,
    years_experience      numeric(4,1),
    -- CV original : immuable, jamais écrasé
    original_cv_path      text,
    original_cv_filename  text,
    original_cv_sha256    char(64),
    -- Données structurées produites par CV ANALYST puis validées par l'humain
    experiences           jsonb NOT NULL DEFAULT '[]',
    education             jsonb NOT NULL DEFAULT '[]',
    skills                jsonb NOT NULL DEFAULT '{}',
    software              jsonb NOT NULL DEFAULT '[]',
    languages             jsonb NOT NULL DEFAULT '[]',
    certifications        jsonb NOT NULL DEFAULT '[]',
    strengths             jsonb NOT NULL DEFAULT '[]',
    gaps                  jsonb NOT NULL DEFAULT '[]',
    suggested_titles      jsonb NOT NULL DEFAULT '[]',
    contact               jsonb NOT NULL DEFAULT '{}',  -- email, phone, linkedin, city
    -- Recherche sémantique
    embedding             vector(1536),
    validated_by_user     boolean NOT NULL DEFAULT false,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX ux_profiles_active_per_user
    ON profiles(user_id) WHERE is_active;
CREATE INDEX ix_profiles_user ON profiles(user_id);
CREATE INDEX ix_profiles_embedding ON profiles
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

---

## 4. Critères de recherche dynamiques

```sql
CREATE TABLE search_configs (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          text NOT NULL,
    description   text,
    is_active     boolean NOT NULL DEFAULT true,
    current_version integer NOT NULL DEFAULT 1,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, name)
);

-- Historique complet : chaque modification crée une version immuable
CREATE TABLE criteria_versions (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    search_config_id uuid NOT NULL REFERENCES search_configs(id) ON DELETE CASCADE,
    version          integer NOT NULL,
    criteria         jsonb NOT NULL,          -- SearchCriteria sérialisé
    change_reason    text,
    changed_by       uuid REFERENCES users(id) ON DELETE SET NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (search_config_id, version)
);

CREATE TABLE scoring_weights (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    experience      numeric(4,1) NOT NULL DEFAULT 25.0 CHECK (experience >= 0),
    skills          numeric(4,1) NOT NULL DEFAULT 25.0 CHECK (skills >= 0),
    languages       numeric(4,1) NOT NULL DEFAULT 15.0 CHECK (languages >= 0),
    software        numeric(4,1) NOT NULL DEFAULT 15.0 CHECK (software >= 0),
    seniority       numeric(4,1) NOT NULL DEFAULT 10.0 CHECK (seniority >= 0),
    sector          numeric(4,1) NOT NULL DEFAULT 10.0 CHECK (sector >= 0),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id),
    CONSTRAINT weights_positive_total CHECK
        (experience + skills + languages + software + seniority + sector > 0)
);
```

### Structure du JSONB `criteria` (contrat `SearchCriteria`)

```json
{
  "countries": ["ES"],
  "cities": ["Madrid", "Barcelona", "Valencia", "Málaga", "Sevilla"],
  "sectors": ["accounting", "audit", "finance", "tax", "controlling"],
  "job_titles": ["Financial Accountant", "Contable", "Responsable Administrativo y Financiero"],
  "salary_min": 28000,
  "salary_max": 55000,
  "currency": "EUR",
  "experience_min_years": 2,
  "experience_max_years": 15,
  "languages": [
    {"language": "fr", "min_level": "B2", "required": true},
    {"language": "es", "min_level": "B1", "required": false},
    {"language": "en", "min_level": "B1", "required": false}
  ],
  "remote_types": ["onsite", "hybrid", "remote"],
  "contract_types": ["indefinido", "temporal", "autonomo"],
  "company_sizes": ["small", "medium", "large", "enterprise"],
  "require_french_market_link": true,
  "french_requirement": "desired",
  "spanish_level_min": "B1",
  "software": ["SAP", "Excel", "Sage", "Oracle", "Power BI"],
  "published_within_days": 30,
  "min_match_score": 65,
  "max_jobs_per_run": 40,
  "exclude_companies": [],
  "notes": "Priorité aux cabinets comptables servant des clients français."
}
```

---

## 5. Entreprises et preuves

```sql
CREATE TABLE companies (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                  text NOT NULL,
    normalized_name       text NOT NULL,          -- minuscules, sans forme juridique
    city                  text,
    province              text,
    country               char(2) NOT NULL DEFAULT 'ES',
    website               text,
    careers_url           text,
    sector                text,
    size_estimate         text,
    description           text,
    french_market_link    text,
    french_speaking_flag  boolean NOT NULL DEFAULT false,
    confidence            smallint NOT NULL DEFAULT 0 CHECK (confidence BETWEEN 0 AND 100),
    status                evidence_status NOT NULL DEFAULT 'unverified',
    embedding             vector(1536),
    first_seen_at         timestamptz NOT NULL DEFAULT now(),
    last_verified_at      timestamptz,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    UNIQUE (normalized_name, country)
);

CREATE INDEX ix_companies_city ON companies(city);
CREATE INDEX ix_companies_status ON companies(status);
CREATE INDEX ix_companies_french ON companies(french_speaking_flag)
    WHERE french_speaking_flag;

-- Preuve = seule source de vérité pour l'affirmation "francophone"
CREATE TABLE company_evidence (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id   uuid NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    claim_type   text NOT NULL,   -- job_offer|client_reference|subsidiary|language_requirement|other
    quote        text NOT NULL,
    source_url   text,
    verified_at  timestamptz,
    verified_by  uuid REFERENCES users(id) ON DELETE SET NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_evidence_company ON company_evidence(company_id);
```

---

## 6. Offres d'emploi

```sql
CREATE TABLE jobs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id          uuid REFERENCES companies(id) ON DELETE SET NULL,
    company_name_raw    text NOT NULL,
    external_id         text,
    source              text NOT NULL,            -- greenhouse|lever|rss|manual|...
    source_url          text NOT NULL,
    title               text NOT NULL,
    city                text,
    province            text,
    country             char(2) NOT NULL DEFAULT 'ES',
    published_at        date,
    description         text NOT NULL,
    description_hash    char(64) NOT NULL,        -- déduplication
    skills              jsonb NOT NULL DEFAULT '[]',
    software            jsonb NOT NULL DEFAULT '[]',
    languages           jsonb NOT NULL DEFAULT '[]',
    experience_years_min numeric(4,1),
    seniority           text,
    salary_min          numeric(10,2),
    salary_max          numeric(10,2),
    currency            char(3) NOT NULL DEFAULT 'EUR',
    contract_type       text,
    remote_type         remote_type,
    sector              text,
    french_required     boolean NOT NULL DEFAULT false,
    french_desired      boolean NOT NULL DEFAULT false,
    language_of_posting text,
    status              job_status NOT NULL DEFAULT 'discovered',
    duplicate_of        uuid REFERENCES jobs(id) ON DELETE SET NULL,
    embedding           vector(1536),
    first_seen_at       timestamptz NOT NULL DEFAULT now(),
    last_verified_at    timestamptz,
    expires_at          date,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX ux_jobs_source_url ON jobs(source, source_url);
CREATE INDEX ix_jobs_company ON jobs(company_id);
CREATE INDEX ix_jobs_status ON jobs(status);
CREATE INDEX ix_jobs_published ON jobs(published_at DESC);
CREATE INDEX ix_jobs_city ON jobs(city);
CREATE INDEX ix_jobs_hash ON jobs(description_hash);
CREATE INDEX ix_jobs_french ON jobs(french_required, french_desired);
CREATE INDEX ix_jobs_embedding ON jobs
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 200);
```

---

## 7. Matching

```sql
CREATE TABLE job_matches (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id           uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    profile_id       uuid NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    search_config_id uuid NOT NULL REFERENCES search_configs(id) ON DELETE CASCADE,
    score            numeric(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
    subscores        jsonb NOT NULL,   -- {experience, skills, languages, software, seniority, sector}
    weights_snapshot jsonb NOT NULL,   -- poids au moment du calcul
    matched_skills   jsonb NOT NULL DEFAULT '[]',
    missing_skills   jsonb NOT NULL DEFAULT '[]',
    strengths        jsonb NOT NULL DEFAULT '[]',
    weaknesses       jsonb NOT NULL DEFAULT '[]',
    rationale        text,
    recommendation   match_recommendation,
    score_flags      jsonb NOT NULL DEFAULT '[]',
    created_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (job_id, profile_id, search_config_id)
);

CREATE INDEX ix_matches_score ON job_matches(score DESC);
CREATE INDEX ix_matches_config ON job_matches(search_config_id);
```

---

## 8. Documents et ATS

```sql
CREATE TABLE documents (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id             uuid REFERENCES jobs(id) ON DELETE SET NULL,
    kind               document_kind NOT NULL,
    language           char(2) NOT NULL DEFAULT 'fr',
    version            integer NOT NULL DEFAULT 1,
    is_original        boolean NOT NULL DEFAULT false,
    parent_document_id uuid REFERENCES documents(id) ON DELETE SET NULL,
    format             document_format NOT NULL,
    file_path          text NOT NULL,
    file_sha256        char(64),
    content            jsonb NOT NULL DEFAULT '{}',   -- contenu structuré
    ats_score          smallint CHECK (ats_score BETWEEN 0 AND 100),
    created_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, job_id, kind, language, version)
);

CREATE INDEX ix_documents_job ON documents(job_id);
CREATE INDEX ix_documents_user_kind ON documents(user_id, kind);

CREATE TABLE ats_evaluations (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id  uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    cycle        smallint NOT NULL DEFAULT 1 CHECK (cycle BETWEEN 1 AND 3),
    score        smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
    breakdown    jsonb NOT NULL,
    issues       jsonb NOT NULL DEFAULT '[]',
    missing_keywords jsonb NOT NULL DEFAULT '[]',
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, cycle)
);
```

---

## 9. Candidatures

```sql
CREATE TABLE applications (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id           uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    match_id         uuid REFERENCES job_matches(id) ON DELETE SET NULL,
    cv_document_id   uuid REFERENCES documents(id) ON DELETE SET NULL,
    letter_document_id uuid REFERENCES documents(id) ON DELETE SET NULL,
    status           application_status NOT NULL DEFAULT 'draft',
    approved_by_user boolean NOT NULL DEFAULT false,
    applied_at       timestamptz,
    responded_at     timestamptz,
    follow_up_at     timestamptz,
    follow_up_count  smallint NOT NULL DEFAULT 0,
    notes            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, job_id)
);

CREATE INDEX ix_applications_status ON applications(status);
CREATE INDEX ix_applications_followup ON applications(follow_up_at)
    WHERE status IN ('sent','no_response');

CREATE TABLE application_events (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id uuid NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    event_type     text NOT NULL,   -- created|approved|sent|response|interview|follow_up|rejected|note
    payload        jsonb NOT NULL DEFAULT '{}',
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_app_events_app ON application_events(application_id, created_at DESC);
```

---

## 10. Observabilité des agents

```sql
CREATE TABLE agent_runs (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    search_config_id uuid REFERENCES search_configs(id) ON DELETE SET NULL,
    workflow         text NOT NULL,            -- cv_analysis|full_search|follow_up
    status           run_status NOT NULL DEFAULT 'pending',
    input_summary    jsonb NOT NULL DEFAULT '{}',
    output_summary   jsonb NOT NULL DEFAULT '{}',
    error            text,
    tokens_in        integer NOT NULL DEFAULT 0,
    tokens_out       integer NOT NULL DEFAULT 0,
    cost_usd         numeric(10,6) NOT NULL DEFAULT 0,
    llm_calls        integer NOT NULL DEFAULT 0,
    started_at       timestamptz NOT NULL DEFAULT now(),
    finished_at      timestamptz
);

CREATE INDEX ix_runs_user_date ON agent_runs(user_id, started_at DESC);
CREATE INDEX ix_runs_status ON agent_runs(status);

CREATE TABLE agent_steps (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id        uuid NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
    agent         agent_name NOT NULL,
    status        step_status NOT NULL DEFAULT 'pending',
    cycle         smallint NOT NULL DEFAULT 1,
    input_digest  jsonb NOT NULL DEFAULT '{}',
    output_digest jsonb NOT NULL DEFAULT '{}',
    tokens_in     integer NOT NULL DEFAULT 0,
    tokens_out    integer NOT NULL DEFAULT 0,
    latency_ms    integer,
    error         text,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_steps_run ON agent_steps(run_id, created_at);
```

---

## 11. Configuration fournisseur et audit

```sql
CREATE TABLE provider_settings (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider       text NOT NULL DEFAULT 'deepseek',
    api_key_enc    bytea,                 -- Fernet, jamais en clair
    base_url       text,
    model          text NOT NULL DEFAULT 'deepseek-chat',
    is_active      boolean NOT NULL DEFAULT true,
    monthly_budget_usd numeric(10,2) NOT NULL DEFAULT 15.00,
    last_checked_at timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, provider)
);

CREATE TABLE audit_log (
    id         bigserial PRIMARY KEY,
    user_id    uuid REFERENCES users(id) ON DELETE SET NULL,
    action     text NOT NULL,       -- profile.update|criteria.update|application.mark_sent|...
    entity     text,
    entity_id  uuid,
    ip_address inet,
    user_agent text,
    payload    jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_audit_user_date ON audit_log(user_id, created_at DESC);
CREATE INDEX ix_audit_action ON audit_log(action);
```

---

## 12. Vues de reporting

```sql
CREATE VIEW v_dashboard_stats AS
SELECT
    u.id AS user_id,
    (SELECT count(*) FROM jobs j WHERE j.status <> 'expired')             AS jobs_found,
    (SELECT count(*) FROM job_matches m WHERE m.profile_id = p.id
       AND m.score >= 65)                                                 AS jobs_compatible,
    (SELECT count(*) FROM companies c WHERE c.french_speaking_flag)       AS companies_identified,
    (SELECT count(*) FROM documents d WHERE d.user_id = u.id
       AND d.kind = 'cv' AND NOT d.is_original)                           AS cv_generated,
    (SELECT count(*) FROM documents d WHERE d.user_id = u.id
       AND d.kind = 'cover_letter')                                       AS letters_prepared,
    (SELECT count(*) FROM applications a WHERE a.user_id = u.id
       AND a.status <> 'draft')                                           AS applications_sent,
    (SELECT count(*) FROM applications a WHERE a.user_id = u.id
       AND a.responded_at IS NOT NULL)                                    AS applications_answered
FROM users u
LEFT JOIN profiles p ON p.user_id = u.id AND p.is_active;
```

Taux de réponse calculé côté application :
`response_rate = applications_answered / NULLIF(applications_sent, 0)`.

---

## 13. Politique de rétention et effacement (RGPD)

| Donnée | Durée | Mécanisme |
|---|---|---|
| CV originaux | jusqu'à suppression du compte | `DELETE /api/v1/me` |
| Offres expirées | 90 jours après `expires_at` | tâche Celery `purge_expired_jobs` |
| Logs d'audit | 12 mois | tâche Celery `purge_audit_log` |
| Exécutions d'agents | 6 mois (résumé conservé) | tâche Celery `purge_agent_runs` |
| Documents générés | jusqu'à suppression du compte | cascade |

`DELETE /api/v1/me` exécute : suppression des fichiers (CV, documents),
`DELETE FROM users WHERE id = ...` (cascade), purge du cache, journal d'audit
conservé 12 mois avec `user_id = NULL` (obligation de preuve).

---

## 14. Migration initiale

Le schéma ci-dessus est créé par Alembic :

```bash
cd backend
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

L'extension doit être créée avant les tables :

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid
CREATE EXTENSION IF NOT EXISTS citext;     -- emails insensibles à la casse
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector
```
