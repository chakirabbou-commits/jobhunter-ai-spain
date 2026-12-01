# JOBHUNTER AI SPAIN — Architecture technique globale

> Version 1.0 — document de référence (Phase 1)
> Dernière mise à jour : 2026-11-29

---

## 1. Résumé exécutif

**JOBHUNTER AI SPAIN** est un assistant personnel de recherche d'emploi spécialisé
finance / comptabilité en Espagne, avec une priorité absolue : les **entreprises
espagnoles travaillant avec des clients, groupes ou marchés francophones**.

Le produit est un **monolithe modulaire** (pas de microservices prématurés) composé de :

| Couche | Technologie | Rôle |
|---|---|---|
| Frontend | Next.js 15 (App Router) + TypeScript + Tailwind CSS | Tableau de bord, validation humaine |
| Backend | Python 3.12 + FastAPI | API REST, orchestration, règles métier |
| Orchestration IA | LangGraph + DeepSeek API | Workflow 10 agents, état persistant, reprise |
| Base de données | PostgreSQL 16 + pgvector | Données métier + recherche sémantique |
| File de tâches | Celery + Redis | Recherche planifiée, génération de documents |
| Automatisation | n8n | Notifications, déclenchements externes |
| Documents | PyMuPDF, python-docx | Lecture CV, génération DOCX/PDF |

**Décision structurante** : le LLM ne décide jamais seul d'une vérité factuelle
(une entreprise est-elle francophone ? une compétence est-elle réelle ?).
Le LLM **propose**, le code **vérifie**, l'humain **valide**. C'est ce qui rend
le produit défendable face à un recruteur et conforme au RGPD.

---

## 2. Principes d'architecture (ADR)

### ADR-001 — Monolithe modulaire plutôt que microservices
**Contexte** : un seul utilisateur au départ, 10 agents, besoin de rapidité de livraison.
**Décision** : un seul déploiement FastAPI, découpé en modules à frontières nettes
(`agents/`, `ingestion/`, `matching/`, `documents/`).
**Conséquence** : extraction ultérieure possible en workers séparés sans réécriture,
car les agents ne communiquent que via l'état LangGraph et la base.

### ADR-002 — LangGraph comme unique orchestrateur
**Contexte** : le workflow comporte des boucles (ATS ⇄ CV Optimizer, max 3 cycles),
des branches (offre non pertinente → stop) et de la reprise sur erreur.
**Décision** : LangGraph `StateGraph` avec `Checkpointer` PostgreSQL.
Chaque nœud = un agent. Aucun agent n'appelle directement un autre agent.
**Conséquence** : le workflow est inspectable, rejouable, et chaque étape est
tracée dans `agent_runs` / `agent_steps`.

### ADR-003 — Le LLM est un composant remplaçable
**Contexte** : coût, disponibilité, testabilité.
**Décision** : interface `LLMProvider` avec deux implémentations :
`DeepSeekProvider` (production) et `MockProvider` (tests, CI, démo hors ligne).
`LLM_MODE=mock|live` dans la configuration.
**Conséquence** : **tout le pipeline est testable sans clé API et sans coût.**

### ADR-004 — Aucun contournement de protection anti-bot
**Contexte** : InfoJobs, LinkedIn, Indeed interdisent le scraping automatisé.
**Décision** : uniquement des **sources autorisées** :
APIs publiques d'ATS (Greenhouse, Lever, Recruitee, Workable), flux RSS publics,
pages carrières publiques, import manuel/assisté.
Les plateformes fermées sont traitées via **URL de recherche générée + capture
assistée par l'utilisateur** (voir `docs/06-compliance.md`).
**Conséquence** : le produit est légal, stable, et ne casse pas à chaque
changement d'anti-bot. C'est un choix produit, pas une limitation technique.

### ADR-005 — Preuve obligatoire pour toute affirmation « francophone »
**Contexte** : exigence explicite du client ; risque de faux positifs coûteux.
**Décision** : la table `company_evidence` est la **seule** source de vérité.
Un champ `confidence` (0–100) et un statut `verified|inferred|unverified`.
Une entreprise sans preuve n'est **jamais** étiquetée « francophone ».
**Conséquence** : le Company Hunter produit des candidats + preuves, jamais des verdicts.

### ADR-006 — Validation humaine obligatoire avant envoi
**Contexte** : exigence explicite + responsabilité juridique.
**Décision** : l'état `application.status` ne peut passer à `sent` que par une
action utilisateur authentifiée. Aucun agent ne possède de capacité d'envoi
d'e-mail vers un recruteur. Les relances sont **préparées**, jamais envoyées
automatiquement.

---

## 3. Vue d'ensemble (C4 — niveau conteneur)

```mermaid
flowchart TB
    subgraph Client["Navigateur"]
        UI["Next.js 15<br/>Dashboard + Validation"]
    end

    subgraph API["Backend FastAPI"]
        REST["API REST /api/v1"]
        AUTH["Auth JWT + RBAC"]
        SVC["Services métier"]
        GRAPH["LangGraph<br/>Workflow 10 agents"]
        ING["Ingestion autorisée<br/>ATS APIs / RSS / Manuel"]
        DOC["Génération documents<br/>DOCX / PDF"]
    end

    subgraph Async["Traitement asynchrone"]
        CEL["Celery workers"]
        BEAT["Celery beat<br/>recherche quotidienne"]
    end

    subgraph Data["Persistance"]
        PG[("PostgreSQL 16<br/>+ pgvector")]
        REDIS[("Redis<br/>broker + cache")]
        FS[("Stockage fichiers<br/>CV / documents")]
    end

    subgraph Ext["Services externes"]
        DS["DeepSeek API"]
        N8N["n8n"]
        SMTP["SMTP"]
        ATSAPI["APIs ATS publiques"]
    end

    UI -->|HTTPS JSON| REST
    REST --> AUTH --> SVC
    SVC --> GRAPH
    SVC --> ING
    SVC --> DOC
    SVC --> PG
    SVC --> REDIS
    DOC --> FS
    CEL --> GRAPH
    CEL --> ING
    BEAT --> CEL
    CEL --> REDIS
    GRAPH -->|HTTPS| DS
    ING -->|HTTPS| ATSAPI
    SVC -->|webhook| N8N
    N8N --> SMTP
```

---

## 4. Flux de données — le parcours complet

```mermaid
sequenceDiagram
    autonumber
    actor U as Utilisateur
    participant F as Next.js
    participant A as FastAPI
    participant G as LangGraph
    participant D as DeepSeek
    participant P as PostgreSQL
    participant S as Stockage

    U->>F: Upload CV (PDF/DOCX)
    F->>A: POST /cv/upload
    A->>S: stocke original (immuable)
    A->>G: start(run=CV_ANALYSIS)
    G->>D: prompt CV_ANALYST
    D-->>G: profil structuré (JSON)
    G->>P: profile.structured + agent_steps
    A-->>F: profil proposé
    U->>F: valide / corrige le profil
    F->>A: PATCH /profile
    A->>P: profile.version++ (historique)

    U->>F: lance une recherche
    F->>A: POST /runs (search_config_id)
    A->>G: start(run=FULL_SEARCH)
    G->>P: charge critères actualisés
    G->>G: COMPANY_HUNTER (preuves)
    G->>G: JOB_HUNTER (sources autorisées)
    G->>G: dédup + vérification annonces
    G->>D: JOB_MATCHER (scoring)
    G->>G: sélection score >= seuil
    loop max 3 cycles
        G->>D: CV_OPTIMIZER
        G->>D: ATS_EVALUATOR
    end
    G->>D: COVER_LETTER
    G->>D: QUALITY_CONTROLLER
    G->>P: documents + matches + scores
    A-->>F: résultats prêts à valider

    U->>F: valide CV + lettre
    F->>A: POST /applications
    A->>P: application.status = ready
    U->>F: marque "envoyée" (action manuelle)
    F->>A: POST /applications/{id}/mark-sent
    A->>P: status = sent, applied_at
    A->>N8N: webhook relance planifiée
```

---

## 5. Cycle de vie d'une offre

```mermaid
stateDiagram-v2
    [*] --> discovered: JOB_HUNTER
    discovered --> verified: lien HTTP 200 + date fraîche
    discovered --> expired: 404 / date > seuil
    verified --> duplicate: content_hash déjà vu
    verified --> matched: JOB_MATCHER
    duplicate --> [*]
    matched --> rejected: score < seuil
    matched --> shortlisted: score >= seuil
    shortlisted --> documented: CV + lettre générés
    documented --> approved: validation humaine
    documented --> rejected: refus humain
    approved --> sent: action manuelle
    sent --> responded: réponse reçue
    sent --> followup: sans réponse > N jours
    followup --> responded
    responded --> [*]
```

---

## 6. Découpage des modules backend

```
app/
├── core/          # config, sécurité, erreurs, logging, chiffrement
├── db/            # session, base, modèles SQLAlchemy, migrations
├── schemas/       # contrats Pydantic (API + état agents)
├── api/v1/        # routeurs REST (minces : validation + appel service)
├── services/      # logique métier (profil, critères, candidatures)
├── agents/        # 10 agents : 1 fichier = 1 responsabilité + prompt
├── graph/         # StateGraph, nœuds, routage, checkpointer
├── llm/           # provider DeepSeek, mock, budget tokens
├── ingestion/     # adaptateurs de sources autorisées
├── matching/      # moteur de scoring pondéré + explications
├── documents/     # parsing CV, rendu DOCX/PDF, templates
└── workers/       # tâches Celery + planification
```

**Règle de dépendance** : `api → services → (agents | matching | ingestion | documents) → db`.
Un agent n'importe jamais un routeur. Un routeur n'importe jamais un adaptateur
d'ingestion directement.

---

## 7. Modèle de calcul du score de compatibilité

Pondérations par défaut (modifiables par l'utilisateur, stockées en base) :

| Dimension | Poids |
|---|---|
| Expérience | 25 % |
| Compétences comptables/financières | 25 % |
| Langues | 15 % |
| Logiciels | 15 % |
| Niveau du poste | 10 % |
| Secteur | 10 % |

Formule :

```
score = Σ (poids_i × sous_score_i) / Σ poids_i
```

Chaque `sous_score_i ∈ [0,100]` est calculé **de façon déterministe** (code),
pas par le LLM. Le LLM sert uniquement à produire les **justifications
textuelles** et à extraire des compétences implicites de l'annonce.

Cela garantit : reproductibilité, auditabilité, coût nul par offre scorée,
et impossibilité d'« halluciner » un score.

> Détail de l'algorithme : `docs/02-agents.md` § Agent 5.

---

## 8. Gestion des coûts et des tokens

| Mesure | Implémentation |
|---|---|
| Comptage | `agent_steps.tokens_in/out` + coût estimé par modèle |
| Budget par run | `DEEPSEEK_MAX_TOKENS_PER_RUN` → arrêt propre si dépassé |
| Budget mensuel | `DEEPSEEK_MONTHLY_BUDGET_USD` → circuit breaker |
| Économie | scoring déterministe, pas de LLM sur les offres rejetées |
| Cache | hash(annonce + profil + critères) → résultat réutilisé 7 jours |
| Modèle | `deepseek-chat` par défaut, `deepseek-reasoner` sur demande explicite |

---

## 9. Sécurité et RGPD (résumé)

- Clés API **uniquement** côté serveur, chiffrées (Fernet) si stockées en base.
- Mots de passe : Argon2id.
- Documents : stockés hors racine web, noms UUID, accès via endpoint authentifié
  avec vérification de propriété.
- Journal d'audit de toute action sensible.
- Droit à l'effacement : `DELETE /me` → suppression en cascade + purge fichiers.
- Minimisation : le CV complet n'est **jamais** envoyé au LLM si un résumé
  structuré suffit ; les prompts reçoivent des extraits ciblés.
- Détail complet : `docs/06-compliance.md`.

---

## 10. Ce qui est réellement automatisable (honnêteté technique)

| Source | Accès | Méthode retenue |
|---|---|---|
| InfoJobs | API partenaire sur contrat | URL de recherche générée + capture assistée |
| Infoempleo | Pas d'API publique | URL générée + capture assistée |
| Jobandtalent | Pas d'API publique | URL générée + capture assistée |
| Tecnoempleo | Pas d'API publique | URL générée + capture assistée |
| Trabajos.com | Pas d'API publique | URL générée + capture assistée |
| Indeed | API partenaire (Indeed Publisher) | URL générée + capture assistée |
| LinkedIn Jobs | API partenaires uniquement | URL générée + capture assistée |
| EURES | Portail public + exports | Flux public / import CSV |
| APEC, France Travail | **API officielles ouvertes** | Intégration API directe |
| Welcome to the Jungle | Pas d'API publique | URL générée |
| Glassdoor, Monster | Pas d'accès libre | URL générée |
| ATS (Greenhouse, Lever, Recruitee, Workable) | **APIs publiques** | Collecte automatisée légitime |
| Pages carrières d'entreprises | HTML public | Collecte respectueuse (robots.txt, rate-limit) |

**Conclusion** : environ 40 % du volume peut être 100 % automatisé légalement
(ATS + France Travail + APEC + EURES + pages carrières). Le reste passe par un
flux « 1 clic » : la plateforme génère l'URL de recherche exacte, l'utilisateur
colle le résultat, l'agent extrait et structure. C'est le seul modèle durable.

---

## 11. Environnements

| Env | Base | LLM | Usage |
|---|---|---|---|
| `development` | PostgreSQL local (ou SQLite en secours) | `mock` par défaut | dev quotidien |
| `test` | SQLite en mémoire / testcontainers | `mock` | CI |
| `staging` | PostgreSQL managé | `live`, budget bas | recette |
| `production` | PostgreSQL managé + sauvegardes | `live` | usage réel |

---

## 12. Arborescence complète du dépôt

```
jobhunter-ai-spain/
├── docs/
│   ├── 01-architecture.md
│   ├── 02-agents.md
│   ├── 03-database.md
│   ├── 04-api.md
│   ├── 05-mvp-roadmap.md
│   └── 06-compliance.md
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/{config,security,crypto,errors,logging}.py
│   │   ├── db/{base,session,models}.py
│   │   ├── schemas/{profile,criteria,agents,api}.py
│   │   ├── api/v1/{router,auth,profile,cv,criteria,companies,jobs,runs,documents,applications,settings,stats,sources}.py
│   │   ├── services/{profile_service,criteria_service,run_service,application_service,job_service,stats_service,serializers,audit}.py
│   │   ├── agents/{base,cv_analyst,profile_manager,company_hunter,job_hunter,job_matcher,cv_optimizer,ats_evaluator,cover_letter,quality_controller,application_manager,prompts}.py
│   │   ├── graph/{state,workflow}.py
│   │   ├── llm/{provider,deepseek,mock,budget,factory}.py
│   │   ├── ingestion/{base,registry,manual,rss,greenhouse,lever,recruitee,urlbuilder}.py
│   │   ├── matching/{scoring,taxonomy,normalize,dedupe}.py
│   │   ├── documents/{storage,parse,docx_render,cv_text}.py
│   │   └── workers/{celery_app,tasks}.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_scoring.py
│   │   ├── test_cv_parse.py
│   │   ├── test_workflow.py
│   │   ├── test_api.py
│   │   ├── test_dedupe.py
│   │   └── test_prompts_in_sync.py
│   └── scripts/{seed.py,run_search.py}
├── frontend/
│   ├── package.json
│   ├── next.config.ts
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── globals.css
│   │   ├── page.tsx                      # dashboard
│   │   ├── login/page.tsx                # connexion / inscription
│   │   ├── profile/page.tsx
│   │   ├── cv/page.tsx                   # import + analyse
│   │   ├── criteria/page.tsx
│   │   ├── companies/page.tsx
│   │   ├── jobs/page.tsx
│   │   ├── matches/page.tsx
│   │   ├── documents/page.tsx            # CV optimisés + lettres
│   │   ├── applications/page.tsx
│   │   ├── history/page.tsx
│   │   ├── agents/page.tsx
│   │   ├── settings/page.tsx
│   │   └── reports/page.tsx
│   ├── components/{AppShell,Sidebar,StatCard,DataTable,ScoreBadge,AgentCard,FileDropzone,FormField}.tsx
│   └── lib/{api,types,format}.ts
├── infra/
│   ├── docker-compose.yml
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── n8n/workflows/daily-search.json
└── README.md
```

---

## 13. Variables d'environnement

Voir `backend/.env.example` (fichier de référence commenté). Tableau de synthèse :

| Variable | Obligatoire | Défaut | Description |
|---|---|---|---|
| `APP_ENV` | non | `development` | `development\|test\|staging\|production` |
| `APP_SECRET_KEY` | **oui** | — | Signature JWT, ≥ 32 caractères |
| `APP_ENCRYPTION_KEY` | **oui** | — | Fernet, chiffrement des clés fournisseur |
| `DATABASE_URL` | **oui** | — | `postgresql+psycopg://...` |
| `REDIS_URL` | non | — | Broker Celery |
| `LLM_MODE` | non | `mock` | `mock` ou `live` |
| `DEEPSEEK_API_KEY` | si `live` | — | Clé API DeepSeek |
| `DEEPSEEK_BASE_URL` | non | `https://api.deepseek.com` | Compatible OpenAI |
| `DEEPSEEK_MODEL` | non | `deepseek-chat` | Modèle par défaut |
| `DEEPSEEK_MAX_TOKENS_PER_RUN` | non | `120000` | Garde-fou par run |
| `DEEPSEEK_MONTHLY_BUDGET_USD` | non | `15` | Circuit breaker |
| `STORAGE_DIR` | non | `./var/storage` | Documents |
| `UPLOAD_MAX_MB` | non | `10` | Taille max CV |
| `CORS_ORIGINS` | non | `http://localhost:3000` | CSV |
| `SMTP_*` | non | — | Notifications |
| `N8N_WEBHOOK_URL` | non | — | Automatisation |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | non | `720` | Durée JWT |
| `SEARCH_MAX_DAILY_RUNS` | non | `3` | Quota anti-surcharge |

---

## 14. Risques et parades

| Risque | Impact | Parade |
|---|---|---|
| Blocage des sources fermées | Perte de volume | Modèle « capture assistée » + ATS |
| Hallucination LLM | Crédibilité détruite | Scoring déterministe + Quality Controller + validation humaine |
| Coût API explosif | Budgétaire | Mock en dev, budget dur, cache, scoring local |
| Faux « francophone » | Candidatures inutiles | Preuve obligatoire, `confidence`, revue humaine |
| RGPD | Juridique | Minimisation, chiffrement, effacement, audit |
| Boucle ATS infinie | Coût + latence | Max 3 cycles codé en dur |
| CV inventé | Éthique/légal | Contrainte « faits vérifiables uniquement » + diff vs original |
