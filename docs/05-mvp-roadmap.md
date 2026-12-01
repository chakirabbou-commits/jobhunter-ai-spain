# Roadmap et périmètre du MVP

> Phase 5/6 — ce qui est livré, ce qui est testé, ce qui reste.

---

## 1. Découpage des phases

| Phase | Contenu | Statut |
|---|---|---|
| 1. Architecture | ADR, flux, agents, arborescence, env | ✅ livré (`docs/01`, `docs/02`) |
| 2. Conception | DDL, contrats API, prompts | ✅ livré (`docs/03`, `docs/04`, prompts en code) |
| 3. Développement | Backend FastAPI + frontend Next.js | ✅ code livré |
| 4. Intégration | DeepSeek, LangGraph, ingestion, documents | ✅ code livré |
| 5. Tests | Unitaires + workflow + API | ✅ backend testé hors ligne (`LLM_MODE=mock`) |
| 6. Déploiement | Docker Compose, n8n, procédure | ✅ livré (`infra/`, `README.md`) |

---

## 2. Périmètre exact du MVP (v0.1)

### Inclus et fonctionnel

- Authentification JWT, un utilisateur, isolation stricte des données.
- Import CV PDF/DOCX, stockage immuable de l'original, extraction de texte.
- Agent 1 (CV Analyst) → profil structuré, éditable, versionné, validé par l'humain.
- Agent 2 (Profile Manager) → critères dynamiques versionnés, **modifiables sans code**.
- Poids de scoring modifiables (6 dimensions).
- Agent 4 (Job Hunter) via **sources autorisées** :
  - import manuel / capture assistée,
  - flux RSS,
  - APIs publiques Greenhouse / Lever / Recruitee.
- Déduplication par hash + (entreprise, titre, ville).
- Agent 5 (Job Matcher) : scoring **déterministe** + justification LLM.
- Agent 6 (CV Optimizer) → DOCX généré, original conservé.
- Agent 7 (ATS Evaluator) → score interne /100, boucle max 3.
- Agent 8 (Cover Letter) → FR ou ES.
- Agent 9 (Quality Controller) → contrôle bloquant/non bloquant.
- Agent 10 (Application Manager) → suivi, relances préparées, stats.
- Agent 3 (Company Hunter) → entreprises + preuves, confiance, statut.
- Dashboard : 14 pages, cartes de synthèse, tableaux, validation humaine.
- Observabilité : `agent_runs`, `agent_steps`, tokens, coût.
- RGPD : effacement complet, audit, chiffrement des clés.

### Explicitement hors MVP (v0.2+)

| Sujet | Raison | Alternative livrée |
|---|---|---|
| Scraping InfoJobs / LinkedIn / Indeed | Interdit par leurs CGU | URL de recherche générée + capture assistée |
| Envoi automatique de candidatures | Interdit par conception (validation humaine) | `mark-sent` manuel |
| Multi-utilisateurs / équipes | Complexité inutile au départ | modèle prêt (user_id partout) |
| Facturation | Hors périmètre | — |
| Application mobile | Hors périmètre | UI responsive |
| OCR de CV scannés | Qualité variable | message explicite si texte absent |

---

## 3. Critères d'acceptation du MVP

Le MVP est considéré comme livré lorsque :

1. `pytest` passe à 100 % en `LLM_MODE=mock` **sans clé API**.
2. Un CV PDF réel produit un profil structuré en < 30 s (mode mock : < 2 s).
3. Une recherche complète produit au moins un match, un CV DOCX et une lettre.
4. Les poids modifiés changent réellement le classement (test dédié).
5. Aucun endpoint ne permet d'envoyer une candidature.
6. `DELETE /me` supprime fichiers et lignes.
7. Le coût d'un run est visible dans `/runs/{id}/cost`.

---

## 4. Ordre de développement recommandé (v0.2 → v1.0)

1. **API France Travail + APEC** (clés officielles) → +30 % de volume automatisé.
2. **Embeddings pgvector** sur offres et profils → recherche sémantique.
3. **Celery beat** : recherche quotidienne + relances J+10.
4. **n8n** : notification e-mail « 3 nouvelles offres à valider ».
5. **Templates CV** : 3 modèles (classique, moderne, cabinet).
6. **Export PDF** via Playwright (rendu HTML → PDF fidèle).
7. **Multi-CV** : plusieurs versions de profil (comptable / contrôleur / audit).
8. **Tableau de bord comparatif** : 2 offres côte à côte.
9. **Mode « veille »** : surveiller 20 entreprises cibles en continu.

---

## 5. Ce qui n'a PAS pu être testé dans cet environnement

Honnêteté requise :

| Élément | Raison | Comment vérifier |
|---|---|---|
| PostgreSQL réel | Pas de serveur PG local | `docker compose up -d db && alembic upgrade head` |
| Celery / Redis | Pas de Redis local | `docker compose up -d redis worker beat` |
| Génération PDF | Playwright non installé | `playwright install chromium` |
| n8n | Service externe | importer `infra/n8n/workflows/daily-search.json` |

> Le frontend Next.js **a été installé, construit et vérifié dans un navigateur réel**
> (Node.js 24.22.3 local, `npm run build` + `npm run start`).
> **TokenHarbor en mode `live` a été vérifié** : test de connexion et import d'un CV
> réel produisant un profil correct (11 ans, 5 expériences, 3 formations).
> Un repli déterministe (mock) prend le relais si TokenHarbor est injoignable.

**Testé réellement** (voir `backend/tests/`) : scoring, déduplication, parsing
DOCX/PDF, workflow complet en mode mock, API REST via `TestClient`,
génération DOCX, versionnement des critères, garde-fou « pas d'envoi sans
validation », et interface Next.js sur les 14 routes.
