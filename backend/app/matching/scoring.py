"""Moteur de scoring déterministe (Agent 5 — partie calcul).

Le LLM ne calcule jamais le score : il ne fait que justifier des sous-scores
produits ici. Cela garantit reproductibilité, auditabilité et coût nul.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.matching import taxonomy
from app.schemas.criteria import SearchCriteria
from app.schemas.profile import StructuredProfile

DEFAULT_WEIGHTS: dict[str, float] = {
    "experience": 25.0,
    "skills": 25.0,
    "languages": 15.0,
    "software": 15.0,
    "seniority": 10.0,
    "sector": 10.0,
}

SENIORITY_YEARS = {
    "intern": 0.0,
    "junior": 0.0,
    "mid": 2.0,
    "senior": 5.0,
    "lead": 7.0,
    "manager": 9.0,
    "director": 12.0,
}


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _as_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    out: list[str] = []
    for item in value:
        if isinstance(item, dict):
            out.append(str(item.get("name") or item.get("language") or ""))
        else:
            out.append(str(item))
    return [v for v in out if v]


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


# --------------------------------------------------------------------------- #
# Extraction du profil
# --------------------------------------------------------------------------- #
def compute_years_experience(profile: StructuredProfile) -> float:
    """Somme des durées d'expérience (en années), sans double comptage grossier."""
    if profile.years_experience_total and profile.years_experience_total > 0:
        return float(profile.years_experience_total)
    total_months = 0
    today = date.today()
    for exp in profile.experiences:
        start = _parse_ym(exp.start)
        end = _parse_ym(exp.end) or (today if exp.is_current else None)
        if start and end and end > start:
            total_months += (end.year - start.year) * 12 + (end.month - start.month)
    return round(total_months / 12, 1)


def _parse_ym(value: str | None) -> date | None:
    if not value:
        return None
    parts = str(value).replace("/", "-").split("-")
    try:
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 else 1
        return date(year, max(1, min(12, month)), 1)
    except (ValueError, IndexError):
        return None


def profile_skill_set(profile: StructuredProfile) -> set[str]:
    raw: list[str] = list(profile.skills.all_skills())
    corpus = [profile.summary, profile.headline]
    for exp in profile.experiences:
        corpus.extend([exp.title, exp.company])
        corpus.extend(exp.missions)
        corpus.extend(exp.achievements)
    raw.extend(taxonomy.extract_skills(" \n".join(filter(None, corpus))))
    canonical: set[str] = set()
    for item in raw:
        canonical.add(taxonomy.canonical_skill(item) or taxonomy.normalize_text(item))
    return {c for c in canonical if c}


def profile_software_set(profile: StructuredProfile) -> set[str]:
    names = [s.name for s in profile.software]
    names.extend(taxonomy.extract_software(profile.summary or ""))
    return {taxonomy.canonical_software(n) or taxonomy.normalize_text(n) for n in names}


def profile_sector_set(profile: StructuredProfile) -> set[str]:
    sectors: set[str] = set()
    for exp in profile.experiences:
        if exp.sector:
            sectors.update(taxonomy.extract_sectors(exp.sector) or [taxonomy.normalize_text(exp.sector)])
    sectors.update(taxonomy.extract_sectors(profile.summary or ""))
    return sectors


def infer_profile_seniority(profile: StructuredProfile, years: float) -> int:
    ranks = [
        taxonomy.SENIORITY_RANK.get(taxonomy.detect_seniority(exp.title) or "", 2)
        for exp in profile.experiences
    ]
    base = max(ranks) if ranks else 2
    if years >= 12:
        base = max(base, taxonomy.SENIORITY_RANK["manager"])
    elif years >= 7:
        base = max(base, taxonomy.SENIORITY_RANK["senior"])
    elif years < 2:
        base = min(base, taxonomy.SENIORITY_RANK["junior"])
    return base


# --------------------------------------------------------------------------- #
# Sous-scores
# --------------------------------------------------------------------------- #
def _experience_score(profile: StructuredProfile, job: Any, criteria: SearchCriteria) -> float:
    years = compute_years_experience(profile)
    job_min = _get(job, "experience_years_min")
    if job_min is None:
        seniority = _get(job, "seniority")
        job_min = SENIORITY_YEARS.get(str(seniority).lower()) if seniority else None

    if job_min is None:
        score = 70.0
    elif years >= float(job_min):
        over = years - float(job_min)
        score = 100.0 if over <= 10 else 85.0
    else:
        gap = float(job_min) - years
        score = _clamp(100.0 - gap * 20.0)

    if years < criteria.experience_min_years:
        score = min(score, 40.0)
    if years > criteria.experience_max_years:
        score = min(score, 75.0)
    return _clamp(score)


def _overlap_score(required: set[str], owned: set[str], neutral: float = 70.0) -> tuple[float, list[str], list[str]]:
    if not required:
        return neutral, [], []
    matched = sorted(required & owned)
    missing = sorted(required - owned)
    score = 100.0 * len(matched) / len(required)
    return _clamp(score), matched, missing


def _language_score(
    profile: StructuredProfile, job: Any, criteria: SearchCriteria
) -> tuple[float, list[str]]:
    owned = profile.language_map()
    required: list[tuple[str, str | None]] = []

    for lang in _get(job, "languages") or []:
        if isinstance(lang, dict):
            language = str(lang.get("language", "")).lower()
            if lang.get("required") and language:
                required.append((language, lang.get("level")))
    for req in criteria.languages:
        if req.required:
            required.append((req.language, req.min_level))

    # dédoublonnage en gardant le niveau le plus exigeant
    merged: dict[str, str | None] = {}
    for language, level in required:
        if language not in merged or (
            level and taxonomy.CEFR_ORDER.get(str(level).upper(), 0)
            > taxonomy.CEFR_ORDER.get(str(merged[language]).upper(), 0)
        ):
            merged[language] = level

    if not merged:
        score = 75.0
    else:
        points = 0.0
        for language, level in merged.items():
            actual = owned.get(language)
            if actual and taxonomy.level_at_least(actual, level):
                points += 1.0
            elif actual:
                points += 0.5
        score = 100.0 * points / len(merged)

    flags: list[str] = []
    if _get(job, "french_required") and owned.get("fr"):
        score = min(100.0, score + 10.0)
        flags.append("français exigé et présent dans le profil")
    if _get(job, "french_required") and not owned.get("fr"):
        score = max(0.0, score - 15.0)
        flags.append("français exigé mais absent du profil")
    return _clamp(score), flags


def _seniority_score(profile: StructuredProfile, job: Any) -> float:
    years = compute_years_experience(profile)
    profile_rank = infer_profile_seniority(profile, years)
    job_label = _get(job, "seniority")
    if not job_label:
        return 70.0
    job_rank = taxonomy.SENIORITY_RANK.get(str(job_label).lower())
    if job_rank is None:
        return 70.0
    diff = job_rank - profile_rank
    if diff == 0:
        return 100.0
    if diff == 1:
        return 75.0
    if diff >= 2:
        return _clamp(50.0 - (diff - 2) * 15.0)
    return 85.0  # surqualification légère


def _sector_score(profile: StructuredProfile, job: Any, criteria: SearchCriteria) -> float:
    job_sector = _get(job, "sector")
    job_sectors = set(taxonomy.extract_sectors(str(job_sector))) if job_sector else set()
    if job_sector:
        job_sectors.add(taxonomy.normalize_text(str(job_sector)))
    if not job_sectors:
        return 65.0
    if job_sectors & set(criteria.sectors):
        return 100.0
    if job_sectors & profile_sector_set(profile):
        return 90.0
    return 50.0


# --------------------------------------------------------------------------- #
# Score global
# --------------------------------------------------------------------------- #
def score_job(
    profile: StructuredProfile,
    job: Any,
    criteria: SearchCriteria,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}

    job_skills = {
        taxonomy.canonical_skill(s) or taxonomy.normalize_text(s)
        for s in _as_str_list(_get(job, "skills"))
    }
    job_skills.update(taxonomy.extract_skills(_get(job, "description") or ""))
    job_skills.discard("")

    owned_skills = profile_skill_set(profile)
    skills_score, matched_skills, missing_skills = _overlap_score(job_skills, owned_skills)

    job_software = {
        taxonomy.canonical_software(s) or taxonomy.normalize_text(s)
        for s in _as_str_list(_get(job, "software"))
    }
    job_software.update(taxonomy.extract_software(_get(job, "description") or ""))
    job_software.discard("")
    software_score, matched_software, missing_software = _overlap_score(
        job_software, profile_software_set(profile)
    )

    languages_score, language_flags = _language_score(profile, job, criteria)

    subscores = {
        "experience": round(_experience_score(profile, job, criteria), 1),
        "skills": round(skills_score, 1),
        "languages": round(languages_score, 1),
        "software": round(software_score, 1),
        "seniority": round(_seniority_score(profile, job), 1),
        "sector": round(_sector_score(profile, job, criteria), 1),
    }

    total_weight = sum(weights.values()) or 1.0
    total = sum(weights[k] * subscores[k] for k in subscores) / total_weight
    total = round(_clamp(total), 1)

    if total >= 85:
        recommendation = "strong_apply"
    elif total >= 72:
        recommendation = "apply"
    elif total >= 60:
        recommendation = "consider"
    else:
        recommendation = "skip"

    strengths: list[str] = []
    weaknesses: list[str] = []
    if subscores["skills"] >= 75:
        strengths.append("Compétences métier bien couvertes")
    if subscores["languages"] >= 85:
        strengths.append("Profil linguistique aligné avec l'offre")
    if subscores["software"] >= 75:
        strengths.append("Logiciels attendus maîtrisés")
    if subscores["experience"] < 60:
        weaknesses.append("Écart d'expérience avec l'offre")
    if subscores["skills"] < 50:
        weaknesses.append("Compétences clés manquantes")
    if missing_software:
        weaknesses.append("Logiciels non maîtrisés : " + ", ".join(missing_software[:3]))
    if language_flags:
        weaknesses.extend(f for f in language_flags if "absent" in f)

    return {
        "score": total,
        "subscores": subscores,
        "weights_snapshot": weights,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_software": matched_software,
        "missing_software": missing_software,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "recommendation": recommendation,
        "language_flags": language_flags,
    }


def fallback_rationale(job: Any, result: dict[str, Any]) -> str:
    """Justification déterministe, utilisée si le LLM est indisponible."""
    subs = result["subscores"]
    title = _get(job, "title") or "ce poste"
    company = _get(job, "company_name") or _get(job, "company_name_raw") or "l'entreprise"
    parts = [
        f"Score de {result['score']}/100 pour {title} chez {company}.",
        f"Compétences {subs['skills']:.0f}/100, langues {subs['languages']:.0f}/100, "
        f"logiciels {subs['software']:.0f}/100, expérience {subs['experience']:.0f}/100.",
    ]
    if result["missing_skills"]:
        parts.append("À combler : " + ", ".join(result["missing_skills"][:4]) + ".")
    if result["matched_skills"]:
        parts.append("Points d'appui : " + ", ".join(result["matched_skills"][:4]) + ".")
    return " ".join(parts)
