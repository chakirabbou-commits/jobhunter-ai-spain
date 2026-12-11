# Projection des bonnes pratiques de JobHunterAI sur JOBHUNTER AI SPAIN

Source d'inspiration : <https://jobhunterai.com> (analyse du site public, déc. 2026).
Objectif : reprendre les **piliers produit** qui font revenir l'utilisateur, en les
adaptant à ton positionnement (**finance/comptabilité en Espagne, francophone,
validation humaine, 0 € de coût LLM**).

---

## 1. Correspondance pilier par pilier

| Pilier JobHunterAI | Ce que fait le site | Ton app aujourd'hui | Projection / amélioration |
|---|---|---|---|
| **Upload CV + analyse instantanée** | Import, analyse, feedback immédiat | Import CV + extraction (CV Analyst) + profil validé | ✅ Déjà solide. Ajouter un **résumé de qualité du CV** (score + 3 axes) sur la page Profil |
| **CV Review & Optimization** | Feedback actionnable, rôle par rôle | Génération CV adapté + lettres | ✅ via « Valider » par offre. Ajouter un **aperçu ATS avant génération** |
| **ATS Optimization** | Score ATS, mots-clés manquants | Agent ATS + QC sur documents générés | Afficher l'**ATS estimé** aussi dans la liste des offres (pas seulement après génération) |
| **Smart Job Matching (score)** | Score de compatibilité sur des milliers d'offres | Score déterministe 6 dimensions | ✅ **Déjà fait** : colonne **Score** ajoutée sur Offres, triée |
| **Skills Gap Analysis** | Compétences à acquérir | `missing_skills` présent dans les matchs, non consolidé | ✅ **Implémenté** : page **Compétences** (`/insights`) avec couverture % et priorités |
| **Interview Practice** | Questions IA par poste | Absent | ✅ **Implémenté** : bouton **Entretien** par offre → questions + conseils |
| **External Job Integration** | Coller une offre trouvée ailleurs | Import assisté + « Valider » | ✅ Déjà là. Ajouter un **lien « Coller une offre »** plus visible |
| **Progress dashboard** | Progression, activité récente, délais | Stats + derniers runs | Enrichir : **flux d'activité** (CV analysé, X offres, entretien prêt) |
| **CV Templates** | Galerie de modèles | Un seul format ATS-Pro | Ajouter 2–3 **modèles ATS** (sobre, moderne) |
| **Onboarding « 3 étapes »** | Comment ça marche | Absent | Ajouter une **page/bandeau « Comment ça marche »** |
| **Free to try (landing)** | Page marketing | App directe | Optionnel : mini landing publique |

---

## 2. Ce qui a été livré maintenant

### a) Analyse des compétences (`/insights`)
- Endpoint `GET /insights/skills-gap?config_id=…`.
- Agrège les `missing_skills` de tous les matchs, calcule :
  - **couverture** = compétences détenues / compétences demandées ;
  - **top écarts** = compétences les plus demandées que le profil n'a pas.
- Page frontend **Compétences** (nouvel onglet), avec barres de priorité.

### b) Préparation d'entretien (par offre)
- Endpoint `POST /jobs/{id}/interview`.
- Génère 10 questions adaptées : motivation, compétences demandées, **compétences manquantes détectées**, comportemental, salaire, questions à poser.
- Bouton **Entretien** sur chaque offre → modal avec question + « pourquoi » + conseil (méthode STAR).
- Base déterministe (fonctionne hors ligne) ; extensible à un LLM plus tard.

---

## 3. Roadmap priorisée (prochaines étapes)

### Priorité 1 — Effet immédiat sur les candidatures
1. **ATS estimé dans la liste des offres** (score avant génération, pas seulement après).
2. **Flux d'activité** sur le tableau de bord (CV analysé, offres trouvées, entretien prêt).
3. **Onboarding « Comment ça marche »** (3 étapes) + état vide guidé.

### Priorité 2 — Différenciation
4. **Entretien avec réponses suggérées** (génération LLM des pistes de réponse, repli déterministe).
5. **Modèles de CV** (2–3 variantes ATS selon le poste).
6. **Lettre de motivation par offre** déjà là ; ajouter un **éditeur** avant export.

### Priorité 3 — Rétention / confiance
7. **Suivi des relances** (rappels candidature sans réponse).
8. **Score de qualité de candidature** (CV + lettre + adéquation) avant envoi.
9. **Export d'un rapport PDF** de la recherche (déjà partiel via Rapports).

---

## 4. Garde-fous à conserver (ce que le site ne fait pas)
- **Validation humaine obligatoire** : aucune candidature envoyée automatiquement.
- **Aucun scraping** de plateformes fermées ; APIs publiques / recherche assistée.
- **Score calculé par code**, le LLM n'explique que.
- **Coût LLM 0 €** : repli déterministe systématique.
- **RGPD** : minimisation, export/effacement, clés chiffrées.