# Conformité légale, RGPD et éthique de la collecte

---

## 1. Position du problème

Le projet demande de « scanner » InfoJobs, LinkedIn, Indeed, Glassdoor, etc.
Ces plateformes **interdisent contractuellement** l'extraction automatisée
(CGU + `robots.txt` + protection technique). Les contourner exposerait
l'utilisateur à :

- un bannissement de compte ;
- une action en concurrence déloyale / violation de base de données
  (art. 123-1 CPI espagnol, directive 96/9/CE) ;
- une rupture de service à chaque mise à jour anti-bot.

**Décision produit** : ne jamais contourner une protection. Le produit reste
légal, stable et défendable. C'est un avantage, pas une contrainte.

---

## 2. Sources et statut d'accès

| Source | Statut | Intégration retenue |
|---|---|---|
| France Travail (ex-Pôle Emploi) | API officielle gratuite | ✅ collecte automatisée |
| APEC | API officielle | ✅ collecte automatisée |
| EURES | Portail public européen | ✅ flux / export |
| Greenhouse | API publique de job board | ✅ collecte automatisée |
| Lever | API publique de job board | ✅ collecte automatisée |
| Recruitee | API publique | ✅ collecte automatisée |
| Workable | API publique | ✅ collecte automatisée |
| Pages carrières d'entreprises | HTML public | ✅ collecte respectueuse (robots.txt, 1 req/s) |
| InfoJobs | API partenaire sur contrat | ⚠️ URL générée + capture assistée |
| Infoempleo, Jobandtalent, Tecnoempleo, Trabajos.com | Pas d'API publique | ⚠️ URL générée + capture assistée |
| Indeed | API partenaire (Publisher) | ⚠️ URL générée + capture assistée |
| LinkedIn Jobs | API partenaires uniquement | ⚠️ URL générée + capture assistée |
| Glassdoor, Monster | Pas d'accès libre | ⚠️ URL générée + capture assistée |

### Le modèle « capture assistée »

1. La plateforme génère l'**URL de recherche exacte** (mots-clés, ville, date).
2. L'utilisateur l'ouvre dans son navigateur (session normale, il est connecté).
3. Il colle l'URL de l'annonce (ou le texte) dans le champ d'import.
4. JOB HUNTER extrait, structure, déduplique et score.

Ce modèle est **explicitement autorisé** : c'est l'utilisateur qui consulte une
page publique avec son propre navigateur. Aucun scraping automatisé.

---

## 3. RGPD — base légale et principes

| Principe (art. 5) | Mise en œuvre |
|---|---|
| Licéité | Exécution du contrat (compte utilisateur) |
| Minimisation | Le CV complet n'est jamais envoyé au LLM ; extraits ciblés |
| Exactitude | Profil validé par l'humain, versionné, corrigeable |
| Limitation de conservation | Purges planifiées (voir `docs/03` § 13) |
| Intégrité/confidentialité | Chiffrement au repos des clés, Argon2id, JWT court |
| Responsabilité | Journal d'audit, registre des traitements |

### Droits des personnes

| Droit | Implémentation |
|---|---|
| Accès | `GET /profile`, `GET /documents`, `GET /applications` |
| Rectification | `PATCH /profile`, édition des critères |
| Effacement | `DELETE /me` (cascade + purge fichiers) |
| Portabilité | `GET /me/export` (JSON) |
| Opposition | Désactivation d'un run, suppression du compte |

### Transferts hors UE

DeepSeek est un fournisseur établi hors UE. Mesures :

1. **Aucune donnée d'identification directe** dans les prompts (nom, e-mail,
   téléphone, adresse retirés avant envoi — remplacés par des jetons).
2. **Pseudonymisation** : le LLM reçoit `[CANDIDATE]`, `[COMPANY_A]`.
3. Information de l'utilisateur dans les paramètres (fournisseur, pays, finalité).
4. Possibilité de passer en **mode local** (`LLM_MODE=mock` ou provider
   compatible OpenAI auto-hébergé) sans changer le code.
5. Aucun profilage automatisé produisant des effets juridiques : la décision
   d'envoyer une candidature est **toujours humaine**.

> **Recommandation** : pour un usage professionnel réel, ajouter un accord de
> sous-traitance (DPA) avec le fournisseur LLM et documenter le transfert dans
> le registre des traitements.

---

## 4. Éthique de l'IA dans le recrutement

- Aucun agent ne prend de décision d'embauche.
- Le score de compatibilité est **explicable** (sous-scores + justification).
- Le score ATS est présenté comme une **estimation interne**, jamais comme un
  verdict d'un logiciel propriétaire.
- Aucune inférence sur l'âge, le genre, l'origine, la santé, la religion,
  la situation familiale. Ces champs sont **absents du schéma** et le
  Quality Controller rejette toute mention.
- Le CV original est conservé : l'utilisateur peut toujours vérifier ce qui a
  été modifié (`documents.changes`).

---

## 5. Sécurité applicative

| Contrôle | Détail |
|---|---|
| Mots de passe | Argon2id (`argon2-cffi`) |
| JWT | HS256, expiration 12 h, `sub` = user_id |
| Isolation | Chaque requête filtre par `user_id` issu du token |
| Upload | Taille max, extension + signature magic bytes, stockage hors web root |
| Path traversal | Nom de fichier généré (UUID), jamais le nom client |
| Clés API | Fernet (`APP_ENCRYPTION_KEY`), jamais renvoyées en clair |
| Rate limiting | 60 req/min/utilisateur sur les routes coûteuses |
| CORS | Liste blanche explicite |
| En-têtes | `X-Content-Type-Options`, `X-Frame-Options: DENY`, CSP |
| Logs | Aucune donnée personnelle en clair, aucune clé |

---

## 6. Ce que le produit refuse de faire (par conception)

1. Envoyer une candidature sans validation humaine.
2. Inventer un diplôme, une expérience ou un niveau de langue.
3. Étiqueter une entreprise « francophone » sans preuve sourcée.
4. Contourner un CAPTCHA, un `robots.txt` ou une limitation d'API.
5. Revendre ou partager les données de l'utilisateur.
6. Scorer une offre sur des critères protégés par la loi.

Ces refus sont **codés** (absence de capacité) et **testés**.
