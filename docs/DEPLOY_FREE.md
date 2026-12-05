# Déploiement gratuit et permanent (0 €)

## Pourquoi la page « Failed to fetch »

Le frontend est hébergé sur **GitHub Pages** (URL stable), mais il appelle le
**backend** via un **tunnel Cloudflare rapide** (`*.trycloudflare.com`). Or :

- un quick tunnel génère une **URL différente à chaque démarrage** ;
- il **s'arrête dès que le PC ou le processus `cloudflared` s'arrête**.

Résultat : l'URL de l'API gravée dans le frontend devient morte → « Failed to
fetch » sur la page de connexion.

**La vraie solution** : héberger le backend sur une plateforme gratuite avec une
**URL fixe**, et pointer GitHub Pages dessus une fois pour toutes.

---

## Solution recommandée : Render (API) + Neon (PostgreSQL) — 0 €

### 1. Base de données gratuite (Neon)

1. Créer un compte sur <https://neon.tech> puis un projet (région Europe).
2. Copier la **connection string**, par ex. :
   ```
   postgresql://user:motdepasse@ep-xxx.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ```
3. La transformer pour SQLAlchemy/psycopg3 en préfixant le driver :
   ```
   postgresql+psycopg://user:motdepasse@ep-xxx.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ```
   → c'est votre `DATABASE_URL`.

> Alternative : Supabase, Railway, ou tout PostgreSQL gratuit.

### 2. Backend sur Render (offre gratuite, URL fixe)

1. Créer un compte sur <https://render.com>.
2. **New → Blueprint**, sélectionner le dépôt `chakirabbou-commits/jobhunter-ai-spain`.
   Render lit le fichier `render.yaml` à la racine.
3. Renseigner les variables secrètes demandées :

   | Variable | Valeur |
   |---|---|
   | `DATABASE_URL` | la chaîne Neon ci-dessus (`postgresql+psycopg://…`) |
   | `APP_ENCRYPTION_KEY` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
   | `TOKENHARBOR_API_KEY` | votre clé TokenHarbor (`thk_…`) |

   (`APP_SECRET_KEY` est généré automatiquement par Render.)
4. Déployer. L'API sera disponible sur :
   ```
   https://jobhunter-ai-spain-api.onrender.com
   ```
   Vérifier : `https://jobhunter-ai-spain-api.onrender.com/health` → `{"status":"ok",...}`.

5. **(Facultatif) créer le compte de démo** : dans Render → onglet **Shell** :
   ```bash
   python scripts/seed.py
   ```
   → `demo@jobhunter.local` / `DemoPassword123!`.

### 3. Pointer GitHub Pages sur l'API Render

Depuis la racine du dépôt, une seule commande (script fourni) :

```powershell
.\scripts\deploy_pages.ps1 -ApiUrl "https://jobhunter-ai-spain-api.onrender.com/api/v1"
```

Elle reconstruit l'export statique avec la bonne URL d'API et le publie sur la
branche `gh-pages`. Ensuite l'app est stable et ne dépend plus du PC.

---

## Points à connaître (offre gratuite Render)

- **Veille** : après ~15 min sans trafic, l'instance gratuite s'endort. La
  première requête suivante met ~30–60 s à répondre (« cold start »).
- **Stockage** : le disque est **éphémère**. Les PDF/DOCX générés sont
  regénérés à la demande (bouton « Valider »). La base Neon, elle, est
  persistante.
- **CORS** : déjà réglé dans `render.yaml` (`https://chakirabbou-commits.github.io`).
- **Clés** : ne jamais committer `.env`. Les secrets vivent dans le dashboard
  Render (chiffrés). La clé `TOKENHARBOR_API_KEY` peut aussi être saisie plus
  tard via la page Réglages de l'app (stockée chiffrée en base).

## Dépannage rapide

| Symptôme | Cause | Correctif |
|---|---|---|
| `Failed to fetch` sur Pages | mauvais/ancienne URL d'API | relancer `scripts\deploy_pages.ps1 -ApiUrl "<url exacte>"` |
| `502` au 1er accès | cold start Render | attendre ~1 min et recharger |
| `500` sur login | tables absentes | vérifier `APP_ENV=staging` (crée les tables) ou lancer `alembic upgrade head` |
| CORS bloqué | origine non autorisée | ajouter l'origine à `CORS_ORIGINS` puis redéployer |

## Alternative rapide (temporaire) : tunnel + redéploiement

Si vous ne voulez pas d'hébergeur tout de suite, on peut relancer un tunnel et
reconstruire Pages ; mais **ça recassera au prochain redémarrage** :

```powershell
# Terminal 1 : backend
cd backend; $env:PYTHONPATH=(Get-Location); ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# Terminal 2 : tunnel
& 'C:\Users\admin\Documents\Pv2\.tools\cloudflared.exe' tunnel --url http://localhost:8000 --no-autoupdate
# puis, avec l'URL affichée :
.\scripts\deploy_pages.ps1 -ApiUrl "https://<url>.trycloudflare.com/api/v1"
```
