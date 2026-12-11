# JOBHUNTER AI SPAIN

Assistant de recherche d'emploi **finance / comptabilité en Espagne**, avec priorité aux
entreprises espagnoles travaillant avec des clients, groupes ou marchés **francophones**.

> **Principe non négociable** : le LLM propose, le code vérifie, l'humain valide.
> Aucune candidature n'est envoyée automatiquement. Aucune entreprise n'est dite
> « francophone » sans preuve sourcée.

---

## 1. Ce qui est livré

| Bloc | Contenu |
|---|---|
| Backend | FastAPI, SQLAlchemy 2, JWT Argon2id, 10 agents, LangGraph, TokenHarbor (DeepSeek en option) / mock |
| Base | PostgreSQL 16 + pgvector en cible ; SQLite en développement/test |
| Matching | Score déterministe pondéré (6 dimensions), explicable et reproductible |
| Documents | Extraction PDF/DOCX, génération **DOCX + PDF ATS Pro** de CV et lettres en **FR / ES / EN** |
| Sources | APIs publiques Greenhouse / Lever / Recruitee / RSS / France Travail / **Adzuna** (ETT incluses) + import assisté |
| Frontend | Next.js 15 App Router, TypeScript, Tailwind, 13 pages |
| Infra | Docker Compose (PostgreSQL, Redis, API, worker, beat, frontend, n8n) |
| Qualité | 87 tests backend exécutés avec succès en `LLM_MODE=mock` |
| Conformité | RGPD (export, effacement, audit, chiffrement des clés, minimisation) |

Documentation détaillée : [`docs/`](docs/) — architecture, agents et prompts, base,
API, roadmap, conformité.

---

## 2. Démarrage rapide (Windows)

```powershell
# Depuis la racine du dépôt
& "C:\Users\admin\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Copy-Item backend\.env.example backend\.env
# Éditer backend\.env si nécessaire (LLM_MODE=mock par défaut)

cd backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

> **Windows — serveur qui plante ?** Le `ProactorEventLoop` d'asyncio peut mourir
> sur une coupure réseau (`OSError WinError 64`). Utilisez alors le lanceur robuste
> (SelectorEventLoop + redémarrage auto) :
>
> ```powershell
> cd backend
> $env:PYTHONPATH = (Get-Location).Path
> ..\.venv\Scripts\python.exe scripts\serve.py
> ```

> Le chemin du Python 3.12 dépend de votre installation. `py -3.12` fonctionne aussi
> si le lanceur Windows est installé. Sur macOS/Linux : `python3.12 -m venv .venv`.

API : <http://localhost:8000> · Swagger : <http://localhost:8000/docs> · Santé : `/health`.

### Créer un jeu de démonstration

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe scripts\seed.py
```

Cela crée `demo@jobhunter.local` / `DemoPassword123!`, un profil validé et des critères
pointant vers des boards ATS publics. Aucune offre fictive n'est importée : pour
collecter de vraies offres, voir `scripts/fetch_jobs.py` plus bas.

### Lancer une recherche complète hors ligne

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe scripts\run_search.py --email demo@jobhunter.local --include-imported
```

Sans `--include-imported`, seules les sources autorisées configurées dans les critères
(`sources: [{kind, identifier}]`) sont interrogées. Avec l'option, les offres déjà
importées sont réutilisées : le pipeline génère alors matchs, CV DOCX et lettres.

### Agences d'intérim (ETT) et job boards via Adzuna

Les ETT (Adecco, Randstad, Crit Interim…) et les job boards espagnols ne publient pas
d'API/RSS public. Le connecteur **Adzuna** (`kind: adzuna`) récupère leurs offres
réellement publiées, filtrées par mots-clés + ville + pays des critères. Elles
apparaissent dans « N offre(s) dans ce périmètre » et dans le Matching.

Clés gratuites sur <https://developer.adzuna.com> puis, dans `backend/.env` :

```
ADZUNA_APP_ID=...
ADZUNA_APP_KEY=...
ADZUNA_COUNTRY=es
```

Dans les critères : `sources: [{"kind": "adzuna", "identifier": "es"}]` (ajouté par
défaut par `scripts/seed.py`). Les ETT sont aussi proposées en **recherche assistée**
(`kind: ett` du catalogue, sélection dans la page Critères).

### Extraction du CV (expériences et formations)

Le CV ANALYST extrait de façon déterministe (et, en mode `live`, via **TokenHarbor** qui
est ensuite revérifié sur le texte source) :

- les **expériences** : intitulé, entreprise, ville, dates (`YYYY-MM`), poste en cours ;
- les **formations** : diplôme, établissement, année.

Formats reconnus : date sur la même ligne que le poste, date sur une ligne séparée
avant ou après l'en-tête, mois en lettres (FR/ES/EN) ou `MM/AAAA`. Les rubriques
`EXPÉRIENCES PROFESSIONNELLES`, `PARCOURS`, `EXPERIENCIA PROFESIONAL`, `FORMATION`,
`ÉTUDES`, `FORMACIÓN ACADÉMICA`, etc. sont prises en charge.

Si un CV a été importé avant cette amélioration **et que le fichier original est
encore présent**, on peut relancer l'analyse sans re-uploader :

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe scripts\repair_profiles.py
```

Sur la page Profil, le bouton **« Réanalyser le CV »** fait la même chose pour le
profil courant. Si le fichier original a été supprimé, il faut ré-uploader le CV
depuis la page « Import CV ».

---

## 3. Tests

```powershell
cd backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe -m pytest -q
```

Résultat vérifié dans cet environnement : **87 passed**.

Couverture réelle :

- scoring déterministe, pondérations, langues, expérience ;
- déduplication (hash + clé métier) ;
- extraction DOCX et PDF réels, heuristiques de contact ;
- extraction des expériences et formations (dates sur ligne séparée, mois FR/ES/EN) ;
- workflow LangGraph complet en mode mock (CV, ATS, lettre, QC) ;
- API via `TestClient` : auth, réglages, critères, import, upload CV, candidatures, RGPD ;
- garde-fou : `mark-sent` refuse sans approbation humaine (`409 NOT_APPROVED`) ;
- cohérence des 10 agents et de leurs prompts.

---

## 4. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local   # ou éditer NEXT_PUBLIC_API_URL
npm run dev
```

Pages : dashboard, profil, import CV, critères, entreprises, offres, matching,
compétences, documents, candidatures, historique, agents, réglages, rapports, connexion.

### Installation locale de Node.js

Node.js **v24.22.3 LTS** a été installé dans `.tools/node` (dossier ignoré par Git) et
ajouté au `PATH` utilisateur. Vérification :

```powershell
node --version    # v24.22.3
npm.cmd --version # 11.19.1
```

Si PowerShell bloque `npm.ps1` (politique d'exécution), utiliser `npm.cmd` :

```powershell
cd frontend
npm.cmd install
npm.cmd run build
npm.cmd run start
```

Le build de production et les pages ont été vérifiés dans un navigateur réel
(dashboard, matching, critères, entreprises, offres, documents, candidatures,
profil, historique, agents, réglages, rapports).

### Aperçu statique de l'interface

[`preview/index.html`](preview/index.html) est une maquette HTML autonome (dashboard,
matching, critères, candidatures, réglages) qui reprend la charte et les composants
du frontend. Elle sert à visualiser le design sans Node.js. **Ce n'est pas
l'application Next.js en exécution** : les données sont fictives.

Pour l'application réelle :

```bash
cd frontend && npm install && npm run dev
```

---

## 5. Docker Compose

```bash
cd infra
cp ../backend/.env.example .env   # optionnel : surcharger les variables
docker compose up --build
```

Services :

| Service | Port | Rôle |
|---|---|---|
| `db` | 5432 | PostgreSQL 16 + pgvector |
| `redis` | 6379 | Broker Celery |
| `backend` | 8000 | API + migrations Alembic au démarrage |
| `worker` | — | Tâches Celery |
| `beat` | — | Planification |
| `frontend` | 3000 | Next.js |
| `n8n` | 5678 | Automatisation (workflow fourni) |

Le workflow n8n est dans [`infra/n8n/workflows/daily-search.json`](infra/n8n/workflows/daily-search.json).
Il déclenche `POST /api/v1/runs` en semaine à 8 h et nécessite `JOBHUNTER_TOKEN`
dans l'environnement n8n.

### Migrations

```bash
cd backend
alembic upgrade head
alembic revision --autogenerate -m "description"
```

La migration initiale `4a1cb6e2fcf5` crée les 17 tables. Elle a été appliquée avec
succès sur SQLite ; PostgreSQL n'était pas disponible localement.

---

## 6. Configuration

Toutes les variables sont documentées dans [`backend/.env.example`](backend/.env.example).
Les plus importantes :

| Variable | Défaut | Rôle |
|---|---|---|
| `APP_ENV` | `development` | `development`, `test`, `staging`, `production` |
| `APP_SECRET_KEY` | dev | Signature JWT — **à changer** |
| `APP_ENCRYPTION_KEY` | vide | Clé Fernet pour les clés fournisseur — **obligatoire en production** |
| `DATABASE_URL` | SQLite | `postgresql+psycopg://...` en production |
| `LLM_MODE` | `mock` | `mock` (déterministe, gratuit) ou `live` (TokenHarbor/DeepSeek) |
| `LLM_PROVIDER` | `tokenharbor` | `tokenharbor` (défaut) ou `deepseek` |
| `TOKENHARBOR_API_KEY` | vide | Clé TokenHarbor — **requise en `live`** |
| `TOKENHARBOR_BASE_URL` | `https://tokenharbor.ai/v1` | Passerelle compatible OpenAI |
| `TOKENHARBOR_MODEL` | `deepseek-v4.1-flash:free` | Modèle utilisé par tous les agents |
| `DEEPSEEK_MONTHLY_BUDGET_USD` | `15` | Circuit breaker budgétaire |
| `STORAGE_DIR` | `./var/storage` | CV et documents générés |
| `CORS_ORIGINS` | `http://localhost:3000` | Origines autorisées (CSV) |

Générer une clé Fernet :

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

La clé API peut aussi être enregistrée via `PUT /api/v1/settings/llm` : elle est chiffrée
en base et n'est jamais renvoyée en clair (seulement masquée).

---

## 7. Architecture

```
Next.js 15 ──HTTP/JSON──> FastAPI /api/v1
                              │
                              ├── services (profil, critères, runs, candidatures)
                              ├── LangGraph (10 agents, boucles ATS/QC bornées)
                              ├── ingestion autorisée (Greenhouse, Lever, Recruitee, RSS)
                              ├── matching déterministe (scoring.py)
                              ├── documents (PyMuPDF, python-docx)
                              └── PostgreSQL + pgvector / Redis / Celery
```

Règle de dépendance : `api → services → (agents | matching | ingestion | documents) → db`.
Un agent n'importe jamais un routeur ; un routeur n'appelle jamais un adaptateur directement.

### Les 10 agents

1. **CV Analyst** — extraction fidèle du CV.
2. **Profile Manager** — normalisation et versionnement des critères.
3. **Company Hunter** — entreprises + preuves, statut `unverified` sans source.
4. **Job Hunter** — filtrage, normalisation, déduplication (sans LLM).
5. **Job Matcher** — score calculé en code, justification LLM.
6. **CV Optimizer** — adaptation sans invention, filtre `sanitize_cv`.
7. **ATS Evaluator** — score interne estimé, maximum 3 cycles.
8. **Cover Letter** — lettre FR/ES ancrée dans les faits.
9. **Quality Controller** — problèmes bloquants/non bloquants.
10. **Application Manager** — suivi, relances préparées, statistiques (sans envoi).

Prompts et contrats : [`docs/02-agents.md`](docs/02-agents.md), code : `backend/app/agents/`.

---

## 8. API (résumé)

Base : `http://localhost:8000/api/v1`. Auth : `Authorization: Bearer <jwt>`.

| Groupe | Routes |
|---|---|
| Auth / RGPD | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `GET /me/export`, `DELETE /me` |
| Profil / CV | `GET|PATCH /profile`, `POST /profile/validate`, `POST /cv/upload` |
| Critères | `GET|POST /search-configs`, `PUT /search-configs/{id}/criteria`, `GET|PUT /scoring-weights` |
| Entreprises | `GET /companies`, `POST /companies/{id}/evidence`, `POST /companies/{id}/verify` |
| Offres | `GET /jobs`, `POST /jobs/import`, `GET /jobs/matches`, `POST /jobs/{id}/rematch`, `POST /jobs/{id}/prepare?languages=fr&languages=es&languages=en` |
| Runs | `POST /runs` (202), `GET /runs`, `GET /runs/{id}`, `POST /runs/{id}/cancel`, `GET /runs/{id}/cost` |
| Documents | `GET /documents`, `GET /documents/{id}/download`, `GET|POST /documents/{id}/ats` |
| Candidatures | `POST /applications`, `POST /applications/{id}/approve`, `POST /applications/{id}/mark-sent`, `POST /applications/{id}/follow-up`, `GET /applications/stats` |
| Réglages | `GET|PUT /settings/llm`, `POST /settings/llm/test`, `GET|PUT /settings/agents` |
| Stats / sources | `GET /stats/dashboard`, `/stats/funnel`, `/stats/timeseries`, `/stats/costs`, `GET /sources`, `/sources/search-urls` |

Contrat complet : [`docs/04-api.md`](docs/04-api.md).

---

## 9. Périmètre, conformité et honnêteté

### Ce qui n'est pas automatisé (par choix)

- **Aucun scraping** d'InfoJobs, LinkedIn, Indeed, Glassdoor, etc. Ces plateformes
  interdisent l'automatisation. La plateforme génère une **URL de recherche** que
  l'utilisateur ouvre, puis colle l'annonce dans l'import assisté.
- **Aucun envoi** de candidature ou d'e-mail à un recruteur. `mark-sent` enregistre
  une action humaine ; l'état `sent` est impossible sans `approved_by_user=true`.
- **Aucune affirmation « francophone »** sans preuve en base (`company_evidence`).

### RGPD

- Clés API chiffrées Fernet, jamais exposées au frontend.
- Mots de passe Argon2id ; JWT signés.
- Documents hors racine web, accès authentifié avec contrôle de propriété.
- Export JSON (`GET /me/export`), effacement complet (`DELETE /me`) avec purge fichiers.
- Journal d'audit des actions sensibles.
- Minimisation : le matching envoie un digest, pas le CV complet, au LLM.

Détail : [`docs/06-compliance.md`](docs/06-compliance.md).

### Ce qui a réellement été testé dans cet environnement

| Élément | Statut |
|---|---|
| Tests backend (77) | ✅ exécutés |
| Pipeline complet mock (matchs, 4 CV DOCX, 2 lettres, QC) | ✅ exécuté via `scripts/run_search.py` |
| TokenHarbor en mode `live` | ✅ vérifié (`/settings/llm/test` + import CV réel) |
| Import CV via TokenHarbor → profil structuré | ✅ 11 ans, 5 expériences, 3 formations correctes |
| Génération ciblée « Valider » : CV + lettres FR/ES/EN en DOCX et PDF | ✅ testée (12 documents, ATS 81–86) |
| PDF ATS Pro + dates localisées (`Alger Algérie Juin 2024 - Mars 2025`) | ✅ vérifié par extraction du texte PDF |
| Migration Alembic initiale sur SQLite | ✅ appliquée (17 tables) |
| Parsing PDF/DOCX réel | ✅ testé |
| API via `TestClient` | ✅ testée |
| Upload CV → profil structuré | ✅ testé |
| Extraction expériences + formations (multi-formats) | ✅ testée (unitaires + upload HTTP) |
| Frontend Next.js (build + exécution) | ✅ Node 24.22.3, `npm run build`, `npm run start` |
| Pages vérifiées dans le navigateur | ✅ dashboard, matching, critères, entreprises, offres, documents, candidatures, profil, historique, agents, réglages, rapports |
| PostgreSQL/pgvector réel | ❌ non testé — pas de serveur PG local |
| DeepSeek `live` | ❌ non testé — pas de clé API |
| Celery/Redis | ❌ non exécuté — paquet Celery/Redis non installable hors ligne |
| n8n | ❌ non importé — service externe |
| Export PDF (Playwright) | ❌ hors MVP, non installé |

Aucune fonctionnalité ci-dessus n'est déclarée « validée » sans test correspondant.

---

## 10. Structure du dépôt

```
docs/                     Architecture, agents, base, API, roadmap, conformité
backend/
  app/
    agents/               10 agents + prompts
    api/v1/               Routeurs REST
    core/                 Config, sécurité, erreurs, chiffrement
    db/                   Modèles SQLAlchemy et session
    documents/            Parsing CV, rendu DOCX, sanitisation
    graph/                État et workflow LangGraph
    ingestion/            Sources autorisées + URL assistées
    llm/                  DeepSeek, mock, budget
    matching/             Taxonomie, normalisation, déduplication, scoring
    schemas/              Contrats Pydantic
    services/             Logique métier
    workers/              Celery
  alembic/                Migration initiale
  scripts/                seed.py, run_search.py, repair_profiles.py
  tests/                  77 tests
frontend/
  app/                    14 pages (dont /login)
  components/             AppShell, Sidebar, tables, badges, formulaires
  lib/                    Client API, types, formatage
infra/                    Dockerfiles, docker-compose, workflow n8n
```

---

## 11. Licence et avertissement

Projet privé. Les scores ATS sont des **estimations internes**, pas une garantie de
passage. Les décisions d'embauche appartiennent aux recruteurs. L'utilisateur reste
responsable de l'exactitude des informations de son CV et de l'envoi de ses candidatures.