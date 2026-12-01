# API REST — contrats v1

> Base : `http://localhost:8000/api/v1`
> Auth : `Authorization: Bearer <jwt>` sur toutes les routes sauf `/auth/*` et `/health`.
> Toutes les réponses d'erreur suivent : `{"detail": "...", "code": "...", "fields": {...}}`.

---

## 1. Authentification

| Méthode | Route | Description |
|---|---|---|
| POST | `/auth/register` | Créer un compte (`email`, `password`, `full_name`) |
| POST | `/auth/login` | Obtient un JWT (OAuth2 password flow) |
| GET | `/auth/me` | Profil utilisateur courant |
| DELETE | `/me` | Effacement RGPD complet du compte |

## 2. Profil

| Méthode | Route | Description |
|---|---|---|
| GET | `/profile` | Profil actif |
| PATCH | `/profile` | Mise à jour manuelle (crée une nouvelle version) |
| POST | `/profile/validate` | Marque le profil comme validé par l'humain |
| GET | `/profile/versions` | Historique des versions |

## 3. CV

| Méthode | Route | Description |
|---|---|---|
| POST | `/cv/upload` | `multipart/form-data` : `file` (PDF/DOCX, ≤ 10 Mo). Stocke l'original, lance l'analyse. |
| POST | `/cv/analyze/{profile_id}` | Relance l'analyse sur le CV stocké |
| GET | `/cv/original/{profile_id}` | Télécharge l'original (contrôle de propriété) |

Réponse `POST /cv/upload` :
```json
{
  "profile_id": "uuid",
  "run_id": "uuid",
  "structured": { "...StructuredProfile..." },
  "warnings": ["..."]
}
```

## 4. Critères de recherche

| Méthode | Route | Description |
|---|---|---|
| GET | `/search-configs` | Liste des profils de recherche |
| POST | `/search-configs` | Créer un profil de recherche |
| GET | `/search-configs/{id}` | Détail + critères actifs |
| PUT | `/search-configs/{id}/criteria` | Remplacer les critères (crée une version) |
| GET | `/search-configs/{id}/versions` | Historique des critères |
| DELETE | `/search-configs/{id}` | Désactiver |
| GET | `/scoring-weights` | Poids actifs |
| PUT | `/scoring-weights` | Modifier les 6 poids (somme > 0) |

## 5. Entreprises

| Méthode | Route | Description |
|---|---|---|
| GET | `/companies?city=&status=&min_confidence=` | Liste filtrée |
| GET | `/companies/{id}` | Détail + preuves |
| POST | `/companies/{id}/evidence` | Ajouter une preuve manuelle (URL + citation) |
| POST | `/companies/{id}/verify` | Valider une preuve (humain) |

## 6. Offres et matching

| Méthode | Route | Description |
|---|---|---|
| GET | `/jobs?city=&source=&q=&french_only=&status=` | Liste paginée |
| GET | `/jobs/{id}` | Détail |
| POST | `/jobs/import` | Import manuel/assisté (JSON ou URL + texte collé) |
| GET | `/jobs/{id}/match` | Score + explications |
| GET | `/jobs/matches?min_score=` | Meilleurs matches avec offre |
| POST | `/jobs/{id}/rematch` | Recalculer avec les poids actuels |

## 7. Exécution des agents

| Méthode | Route | Description |
|---|---|---|
| POST | `/runs` | Lance un run `{"workflow":"full_search","search_config_id":"uuid"}` |
| GET | `/runs` | Historique des runs |
| GET | `/runs/{id}` | Statut + étapes détaillées |
| POST | `/runs/{id}/cancel` | Annule un run en cours |
| GET | `/runs/{id}/cost` | Coût et tokens |

> Un run est **asynchrone**. `POST /runs` retourne `202 Accepted` avec `run_id`.
> En développement (`LLM_MODE=mock`, pas de Redis), le run s'exécute en tâche
> de fond FastAPI (`BackgroundTasks`) pour rester simple.

## 8. Documents

| Méthode | Route | Description |
|---|---|---|
| GET | `/documents?kind=cv&job_id=` | Liste |
| GET | `/documents/{id}` | Métadonnées + contenu structuré |
| GET | `/documents/{id}/download` | Fichier DOCX/PDF (contrôle de propriété) |
| POST | `/documents/{id}/ats` | Relancer l'évaluation ATS |
| GET | `/documents/{id}/ats` | Historique des évaluations |

## 9. Candidatures

| Méthode | Route | Description |
|---|---|---|
| POST | `/applications` | Créer depuis un match + documents |
| GET | `/applications?status=` | Liste |
| GET | `/applications/{id}` | Détail + événements |
| POST | `/applications/{id}/approve` | Validation humaine |
| POST | `/applications/{id}/mark-sent` | **Action humaine** : enregistre l'envoi |
| POST | `/applications/{id}/events` | Ajouter une réponse / note |
| POST | `/applications/{id}/follow-up` | Génère un brouillon de relance (n'envoie pas) |
| GET | `/applications/stats` | Statistiques |

> `mark-sent` exige `approved_by_user = true`, sinon `409 Conflict`.

## 10. Configuration

| Méthode | Route | Description |
|---|---|---|
| GET | `/settings/llm` | Statut fournisseur (clé masquée) |
| PUT | `/settings/llm` | Enregistrer la clé (chiffrée Fernet) + modèle + budget |
| POST | `/settings/llm/test` | Test de connexion (1 appel court) |
| GET | `/settings/agents` | Seuils et garde-fous actifs |
| PUT | `/settings/agents` | Modifier seuils (cycles max, score cible ATS) |

## 11. Statistiques

| Méthode | Route | Description |
|---|---|---|
| GET | `/stats/dashboard` | Cartes du dashboard |
| GET | `/stats/funnel` | Entonnoir découverte → réponse |
| GET | `/stats/timeseries?days=30` | Offres trouvées / candidatures par jour |
| GET | `/stats/costs` | Tokens et coût par agent |
| GET | `/sources` | Catalogue des sources et politique d'accès |
| GET | `/sources/search-urls?q=&city=` | URLs de recherche assistée |

---

## 12. Codes d'erreur métier

| Code | HTTP | Signification |
|---|---|---|
| `AUTH_INVALID` | 401 | JWT absent/expiré |
| `FORBIDDEN` | 403 | Ressource d'un autre utilisateur |
| `NOT_FOUND` | 404 | Ressource inexistante |
| `VALIDATION_ERROR` | 422 | Critères invalides (champ `fields`) |
| `BUDGET_EXCEEDED` | 402 | Budget LLM dépassé |
| `LLM_UNAVAILABLE` | 503 | DeepSeek injoignable après retries |
| `NOT_APPROVED` | 409 | Envoi sans validation humaine |
| `DUPLICATE` | 409 | Offre déjà importée |
| `FILE_TOO_LARGE` | 413 | CV > `UPLOAD_MAX_MB` |
| `UNSUPPORTED_FORMAT` | 415 | Ni PDF ni DOCX |
