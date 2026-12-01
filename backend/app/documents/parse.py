"""Extraction de texte et heuristiques depuis un CV (PDF / DOCX).

L'extraction de texte est déterministe. Les heuristiques servent de
pré-remplissage au CV ANALYST et de repli en mode `mock`.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from app.matching import taxonomy


def extract_text(path: Path, fmt: str | None = None) -> str:
    fmt = fmt or path.suffix.lstrip(".").lower()
    if fmt == "pdf":
        return _extract_pdf(path)
    if fmt == "docx":
        return _extract_docx(path)
    raise ValueError(f"Format non supporté: {fmt}")


def _extract_pdf(path: Path) -> str:
    import pymupdf  # import paresseux : coûteux au démarrage

    parts: list[str] = []
    with pymupdf.open(path) as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    return "\n".join(parts).strip()


def _extract_docx(path: Path) -> str:
    from docx import Document

    document = Document(str(path))
    parts: list[str] = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(parts).strip()


# --------------------------------------------------------------------------- #
# Heuristiques
# --------------------------------------------------------------------------- #
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){2,5}\d{2,4}")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-%]+", re.I)
URL_RE = re.compile(r"https?://\S+")


def extract_contact(text: str) -> dict[str, str | None]:
    email_match = EMAIL_RE.search(text)
    phone_match = PHONE_RE.search(text)
    linkedin_match = LINKEDIN_RE.search(text)
    phone = phone_match.group(0).strip() if phone_match else None
    if phone and sum(c.isdigit() for c in phone) < 7:
        phone = None
    return {
        "email": email_match.group(0) if email_match else None,
        "phone": phone,
        "linkedin": linkedin_match.group(0) if linkedin_match else None,
    }


def guess_name(text: str) -> str | None:
    for line in text.splitlines()[:8]:
        candidate = line.strip()
        if not candidate or len(candidate) > 60:
            continue
        if EMAIL_RE.search(candidate) or URL_RE.search(candidate) or any(c.isdigit() for c in candidate):
            continue
        words = candidate.split()
        if 2 <= len(words) <= 4 and all(w.replace("-", "").replace("'", "").isalpha() for w in words):
            return candidate.title()
    return None


def _months_between(start: str, end: str) -> int:
    start_year, _, start_month = start.partition("-")
    end_year, _, end_month = end.partition("-")
    try:
        return (int(end_year) - int(start_year)) * 12 + (
            int(end_month or 1) - int(start_month or 1)
        )
    except ValueError:
        return 0


def _union_years(intervals: list[tuple[str, str]]) -> float:
    """Somme des périodes fusionnées (évite de double-compter les chevauchements)."""
    spans = [(_months_to_index(s), _months_to_index(e)) for s, e in intervals if s and e]
    spans = [(s, e) for s, e in spans if e > s]
    if not spans:
        return 0.0
    spans.sort()
    merged = [list(spans[0])]
    for start, end in spans[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    total_months = sum(end - start for start, end in merged)
    return round(min(total_months / 12, 45), 1)


def _months_to_index(ym: str) -> int:
    year, _, month = ym.partition("-")
    try:
        return int(year) * 12 + int(month or 1)
    except ValueError:
        return 0


def explicit_years_experience(text: str) -> float | None:
    """Total annoncé explicitement dans le CV (« 11+ years of experience »)."""
    norm = taxonomy.normalize_text(text)
    match = re.search(
        r"(\d{1,2})\s*\+?\s*(?:ans?|annees?|anos?|years?)\b[^\n]{0,60}?"
        r"(?:experience|experiencia|expérience|professionnel|profesional)",
        norm,
    )
    if not match:
        return None
    value = float(match.group(1))
    return value if 0 < value <= 45 else None


def estimate_years_experience(text: str) -> float:
    # 1) Total explicitement annoncé ("11+ years of ... experience", "11 ans d'expérience").
    explicit = explicit_years_experience(text)
    if explicit is not None:
        return explicit

    # 2) Différentiel réel : fusion des périodes des expériences détectées.
    today = date.today()
    intervals: list[tuple[str, str]] = []
    for experience in extract_experiences(text):
        start = experience.get("start")
        if not start:
            continue
        if experience.get("is_current"):
            end = f"{today.year}-{today.month:02d}"
        else:
            end = experience.get("end")
        if end:
            intervals.append((start, end))
    if intervals:
        return _union_years(intervals)

    # 3) Repli : uniquement les plages de la rubrique « expérience ».
    section = split_sections(text).get("experience") or ""
    fallback: list[tuple[str, str]] = []
    for match in DATE_RANGE_RE.finditer(section):
        start = year_month(match.group(1))
        if not start:
            continue
        end_token = match.group(2)
        is_current = bool(
            re.search(r"présent|present|actuel|aujourd|actualidad|now|en cours|actual", end_token, re.I)
        )
        end = f"{today.year}-{today.month:02d}" if is_current else year_month(end_token)
        if end:
            fallback.append((start, end))
    return _union_years(fallback)


def extract_heuristics(text: str) -> dict[str, Any]:
    contact = extract_contact(text)
    languages = [
        {"language": lang, "level": _guess_level(text, lang), "level_source": "inferred"}
        for lang in taxonomy.extract_languages(text)
    ]
    software = [
        {"name": name, "level": "advanced"} for name in taxonomy.extract_software(text)
    ]
    skills = taxonomy.extract_skills(text)
    return {
        "full_name": guess_name(text),
        "contact": contact,
        "languages": languages,
        "software": software,
        "skills": skills,
        "sectors": taxonomy.extract_sectors(text),
        "years_experience": estimate_years_experience(text),
        "seniority": taxonomy.detect_seniority(text),
        "experiences": extract_experiences(text),
        "education": extract_education(text),
    }


def _guess_level(text: str, language: str) -> str:
    """Cherche un niveau CECRL explicitement associé à la langue."""
    aliases = taxonomy.LANGUAGE_CATALOG.get(language, [language])
    norm = taxonomy.normalize_text(text)
    for alias in aliases:
        alias_norm = taxonomy.normalize_text(alias)
        pattern = re.escape(alias_norm) + r"[^.\n]{0,40}?\b(a1|a2|b1|b2|c1|c2|natif|native|materna|maternelle|bilingue|bilingue)\b"
        match = re.search(pattern, norm)
        if match:
            level = match.group(1).upper()
            return "native" if level in ("NATIF", "NATIVE", "MATERNA", "MATERNELLE", "BILINGUE") else level
    return "B2" if language in ("fr", "es", "en") else "B1"


# --------------------------------------------------------------------------- #
# Expériences et formations (extraction déterministe, FR/ES/EN)
# --------------------------------------------------------------------------- #
_MONTHS = (
    "janvier|janv|jan|january|février|fevrier|fevr|fev|february|mars|march|avril|avr|april|"
    "mai|may|juin|jun|june|juillet|juil|july|août|aout|august|septembre|sept|september|"
    "octobre|oct|october|novembre|nov|november|décembre|decembre|dec|december|"
    "enero|ene|febrero|feb|marzo|mar|abril|abr|mayo|junio|julio|agosto|ago|septiembre|sep|"
    "octubre|noviembre|diciembre|dic"
)
_DATE_TOKEN = rf"(?:{_MONTHS})\.?\s*\d{{4}}|\d{{1,2}}[/.\-]\d{{4}}|(?:19|20)\d{{2}}"
DATE_RANGE_RE = re.compile(
    rf"({_DATE_TOKEN})\s*(?:[-–—]|à|a|to|jusqu'à|jusqu'a|until|au)\s*"
    rf"({_DATE_TOKEN}|présent|present|actuel|actuelle|aujourd'hui|aujourd hui|"
    rf"actualidad|now|en cours|actual)",
    re.I,
)
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")

_BULLET_CHARS = ("•", "●", "○", "▪", "▫", "■", "◆", "□", "-", "*", "–", "—", "·", "‣")
_TITLE_HINTS = (
    "comptable", "accountant", "accounting", "controller", "contrôleur", "controleur",
    "controlling", "auditeur", "auditor", "audit", "analyste", "analyst", "finance",
    "financial", "fiscal", "fiscaliste", "treasury", "tresorerie", "trésorerie",
    "responsable", "manager", "directeur", "director", "assistant", "aide-comptable",
    "payroll", "paie", "consultant", "stagiaire", "intern", "contable", "gestor",
    "jefe", "analista", "auditor", "ap", "ar", "gl", "cash", "credit",
    "head of", "chief", "officer", "supervisor", "specialist", "representative",
    "engineer", "administration", "administrative", "advisor", "adviser", "partner",
)
_DEGREE_HINTS = (
    "master", "máster", "magister", "licence", "licenciatura", "grado", "bachelor",
    "mba", "bts", "dut", "bac", "but", "cap", "diplome", "diplôme", "ingenieur",
    "ingénieur", "ingeniero", "doctorat", "doctorado", "phd", "cpa", "acca", "cnam",
    "msc", "maitrise", "maîtrise", "deug", "dea", "dess", "fp", "grado superior",
    "formacion profesional", "formación profesional", "certificat", "certificado",
)
_INSTITUTION_HINTS = (
    "universite", "université", "universidad", "university", "ecole", "école",
    "escuela", "school", "institut", "instituto", "iut", "faculte", "faculté",
    "facultad", "college", "centro", "business school", "iesa", "esic", "esade",
    "ie business", "cnam", "lycee", "lycée",
)
_SECTION_BREAK_HINTS = (
    "technical skills", "core competencies", "core competences", "key skills",
    "skills", "competences", "competencias", "tools", "outils", "langues",
    "languages", "idiomas", "certifications", "interests", "references", "hobbies",
    "soft skills", "hard skills",
)

_MONTH_NUMBERS: dict[str, int] = {
    "jan": 1, "fev": 2, "mar": 3, "avr": 4, "mai": 5, "jun": 6, "jul": 7, "aou": 8,
    "sep": 9, "oct": 10, "nov": 11, "dec": 12, "ene": 1, "abr": 4, "ago": 8, "dic": 12,
    "feb": 2, "aug": 8,
}


def _is_bullet(line: str) -> bool:
    return line.lstrip()[:1] in _BULLET_CHARS


def _clean_bullet(line: str) -> str:
    return line.lstrip().lstrip("".join(_BULLET_CHARS) + " \t").strip()


def _extract_bullets(lines: list[str], limit: int = 6) -> list[str]:
    """Gère les listes dont le marqueur est seul sur sa ligne (« ● » puis le texte)."""
    bullets: list[str] = []
    index = 0
    while index < len(lines) and len(bullets) < limit:
        line = lines[index]
        if _is_bullet(line):
            content = _clean_bullet(line)
            if not content and index + 1 < len(lines):
                content = lines[index + 1].strip()
                index += 1
            if content:
                bullets.append(content)
        index += 1
    return bullets


def _month_number(name: str) -> int | None:
    key = taxonomy.normalize_text(name)[:3]
    return _MONTH_NUMBERS.get(key)


def year_month(token: str | None) -> str | None:
    """Normalise un jeton de date en `YYYY-MM` ou `YYYY`."""
    if not token:
        return None
    token = str(token).strip()
    match = re.match(r"(\d{1,2})[/.\-](\d{4})", token)
    if match:
        month = max(1, min(12, int(match.group(1))))
        return f"{match.group(2)}-{month:02d}"
    match = re.match(rf"({_MONTHS})\.?\s*(\d{{4}})", token, re.I)
    if match:
        month = _month_number(match.group(1))
        return f"{match.group(2)}-{month:02d}" if month else match.group(2)
    match = re.search(r"((?:19|20)\d{2})", token)
    return match.group(1) if match else None


def _matches_hint(norm: str, hints: tuple[str, ...]) -> bool:
    for hint in hints:
        if re.search(rf"(?<![a-z0-9]){re.escape(hint)}(?![a-z0-9])", norm):
            return True
    return False


def _looks_title(value: str) -> bool:
    return _matches_hint(taxonomy.normalize_text(value), _TITLE_HINTS)


def _looks_degree(value: str) -> bool:
    norm = taxonomy.normalize_text(value)
    return any(hint in norm for hint in _DEGREE_HINTS)


def _looks_institution(value: str) -> bool:
    norm = taxonomy.normalize_text(value)
    return any(hint in norm for hint in _INSTITUTION_HINTS)


_COMPANY_HINTS = (
    "sarl", "spa", "s.a.", " s.a", "s.l", "sl ", "ltd", "limited", "inc", "llc",
    "gmbh", "bv", "nv", "group", "groupe", "grupo", "international", "consulting",
    "conseil", "bank", "banque", "corporation", "corp", "solutions", "technologies",
    "services", "partner", "associates", "cabinet", "holding",
)
_COUNTRY_HINTS = {
    "algeria", "algerie", "alger", "spain", "espana", "france", "morocco", "maroc",
    "tunisia", "tunisie", "italy", "italie", "germany", "allemagne", "portugal",
    "belgium", "belgique", "netherlands", "pays-bas", "madrid", "barcelona", "paris",
    "london", "granada", "malaga", "valencia",
}


def _looks_country(value: str) -> bool:
    return taxonomy.normalize_text(value).strip(" -–—|,.") in _COUNTRY_HINTS


def _looks_company(value: str) -> bool:
    return _matches_hint(taxonomy.normalize_text(value), _COMPANY_HINTS)


def _looks_like_section_break(value: str) -> bool:
    norm = taxonomy.normalize_text(value).strip(" :")
    return bool(norm) and len(norm) < 60 and any(
        norm.startswith(hint) for hint in _SECTION_BREAK_HINTS
    )


def _split_header(text: str) -> tuple[str | None, str | None]:
    """Sépare un en-tête d'expérience en (intitulé, entreprise)."""
    cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text)
    parts = [
        part.strip(" -–—|·,.")
        for part in re.split(
            r"\s*[|•·]\s*|\s*[–—]\s*|\s+-\s+|\s{2,}|\s+chez\s+|\s+@\s+|\s+at\s+",
            cleaned,
        )
    ]
    parts = [part for part in parts if part and not _YEAR_RE.fullmatch(part)]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    title = next((part for part in parts if _looks_title(part)), None)
    company = next((part for part in parts if part != title), None)
    if title is None:
        companyish = next((part for part in parts if _looks_company(part)), None)
        if companyish:
            company = companyish
            title = next((part for part in parts if part != companyish), parts[0])
        else:
            title, company = parts[0], parts[1]
    if company == title:
        company = next((part for part in parts if part != title), None)
    if company is None or _looks_country(company):
        company = next(
            (part for part in parts if part != title and not _looks_country(part)),
            company,
        )
    return title, company


def extract_experiences(text: str, limit: int = 10) -> list[dict[str, Any]]:
    """Extrait les expériences à partir d'ancres de dates.

    Robustesse : fonctionne si la date est sur la même ligne que le poste,
    sur la ligne suivante, ou seule sur une ligne.
    """
    if not text or not text.strip():
        return []

    section = split_sections(text).get("experience") or ""
    lines = [line.strip() for line in section.splitlines() if line.strip()]
    anchors = [i for i, line in enumerate(lines) if DATE_RANGE_RE.search(line)]

    if not anchors:  # rubrique absente ou mal détectée : on analyse tout le CV
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        anchors = [i for i, line in enumerate(lines) if DATE_RANGE_RE.search(line)]

    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str | None]] = set()

    for position, anchor in enumerate(anchors):
        stop = anchors[position + 1] if position + 1 < len(anchors) else len(lines)

        start = anchor
        for cursor in range(anchor - 1, max(-1, anchor - 3), -1):
            previous = lines[cursor]
            if _is_bullet(previous) or DATE_RANGE_RE.search(previous):
                break
            if previous.endswith((".", "!", "?", ";")):
                break
            if len(previous) > 70:
                break
            if (
                "|" not in previous
                and not _looks_title(previous)
                and len(previous.split()) >= 4
            ):
                break
            start = cursor

        following_all = [line for line in lines[anchor + 1 : stop] if line.strip()]
        header_lines = [line for line in lines[start:anchor] if line.strip()]
        inline = DATE_RANGE_RE.sub(" ", lines[anchor]).strip(" -–—|")
        candidates = list(header_lines)
        if inline.strip(" -–—|"):
            candidates.append(inline)

        # Certains CV placent la date seule, puis le poste/l'entreprise juste après.
        if not candidates or not _looks_title(" ".join(candidates)):
            consumed = 0
            for line in following_all[:2]:
                if _is_bullet(line) or DATE_RANGE_RE.search(line):
                    break
                candidates.append(line)
                consumed += 1
            following_all = following_all[consumed:]

        match = DATE_RANGE_RE.search(" ".join(lines[start : anchor + 1]))
        start_ym = year_month(match.group(1)) if match else None
        end_token = match.group(2) if match else ""
        is_current = bool(
            re.search(r"présent|present|actuel|aujourd|actualidad|now|en cours|actual", end_token, re.I)
        )
        end_ym = None if is_current else year_month(end_token)

        title, company = _split_header(" | ".join(candidates))

        following = following_all
        if any(_is_bullet(line) for line in following):
            bullets = _extract_bullets(following)
        else:
            cut = len(following)
            for index, line in enumerate(following):
                if _looks_title(line) and len(following) - index <= 2:
                    cut = index
                    break
            bullets = [line for line in following[:cut] if line][:6]

        # Parfois l'intitulé réel est la première puce (en-tête manquant).
        if (
            bullets
            and (title is None or not _looks_title(title))
            and _looks_title(bullets[0])
            and len(bullets[0]) <= 60
            and len(bullets[0].split()) <= 6
        ):
            title, bullets = bullets[0], bullets[1:]
        if not title:
            title = company

        # Nettoyage : une "entreprise" qui ressemble à une phrase est remplacée
        # par la meilleure partie du même en-tête qui ressemble à une société.
        if company and not _looks_company(company):
            for candidate in candidates:
                candidate_title, candidate_company = _split_header(candidate)
                if candidate_company and _looks_company(candidate_company):
                    company = candidate_company
                    break
                if candidate_title and _looks_company(candidate_title):
                    company = candidate_title
                    break

        if company:
            company = re.sub(
                r"[,\s]*(?:two|three|four|five|\d+)\s+successive roles.*$",
                "",
                company,
                flags=re.I,
            ).strip(" ,-–—")

        key = ((title or "").lower(), (company or "").lower(), start_ym)
        if key in seen:
            continue
        seen.add(key)

        results.append(
            {
                "company": company or "Entreprise",
                "title": title or "Poste",
                "city": None,
                "country": None,
                "start": start_ym,
                "end": end_ym,
                "is_current": is_current,
                "sector": None,
                "missions": bullets[:6],
                "achievements": [],
            }
        )
        if len(results) >= limit:
            break

    # Réparation : certaines mises en page mettent le pays sur la ligne de dates.
    text_lines = [line.strip() for line in text.splitlines() if line.strip()]
    for item in results:
        company = item.get("company") or ""
        if company and company != "Entreprise" and not _looks_country(company):
            continue
        year = str(item.get("start") or "")[:4]
        if not year:
            continue
        for index, line in enumerate(text_lines):
            if year not in line:
                continue
            for candidate in reversed(text_lines[max(0, index - 2) : index + 1]):
                if _looks_company(candidate) and not _looks_country(candidate):
                    item["company"] = candidate.split("(")[0].strip(" -–—|,.")
                    break
            break

    # Ordre chronologique inversé (le plus récent en premier), comme sur un CV.
    results.sort(key=lambda item: item.get("start") or "", reverse=True)
    return results


def extract_education(text: str, limit: int = 8) -> list[dict[str, Any]]:
    """Extrait les formations : diplôme, établissement, année."""
    if not text or not text.strip():
        return []

    section = split_sections(text).get("education") or ""
    if not section:
        candidates = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and (_looks_degree(line) or _looks_institution(line))
        ]
        section = "\n".join(candidates)

    results: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None

    def push() -> None:
        nonlocal pending
        if pending and (pending.get("degree") or pending.get("institution")):
            results.append(pending)
        pending = None

    for raw in section.splitlines():
        line = _clean_bullet(raw) if _is_bullet(raw) else raw.strip()
        if not line or len(line) > 220:
            continue
        year_match = _YEAR_RE.search(line)
        year = int(year_match.group(0)) if year_match else None

        if "|" in line:
            parts = [
                part.strip(" -–—|·,.")
                for part in line.split("|")
                if part.strip(" -–—|·,.")
            ]
            degree = next((part for part in parts if _looks_degree(part)), None)
            institution = next((part for part in parts if _looks_institution(part)), None)
            if degree and institution:
                push()
                results.append(
                    {
                        "degree": degree,
                        "institution": institution,
                        "year": year,
                        "eqf_level": None,
                    }
                )
                continue
            if degree and not institution:
                push()
                pending = {"degree": degree, "institution": "", "year": year, "eqf_level": None}
                continue
            if institution and not degree:
                if pending is not None and not pending.get("institution"):
                    pending["institution"] = institution
                    pending["year"] = pending.get("year") or year
                else:
                    push()
                    pending = {
                        "degree": "",
                        "institution": institution,
                        "year": year,
                        "eqf_level": None,
                    }
                continue

        value = _YEAR_RE.sub("", line).strip(" -–—|,()")
        if not value:
            if year and pending is not None and not pending.get("year"):
                pending["year"] = year
            continue

        if (
            not _looks_degree(value)
            and not _looks_institution(value)
            and _looks_like_section_break(value)
        ):
            break

        if _looks_degree(value):
            push()
            pending = {"degree": value, "institution": "", "year": year, "eqf_level": None}
        elif _looks_institution(value):
            if pending is None:
                pending = {"degree": "", "institution": value, "year": year, "eqf_level": None}
            else:
                if pending.get("institution"):
                    push()
                    pending = {"degree": "", "institution": value, "year": year, "eqf_level": None}
                else:
                    pending["institution"] = value
                    pending["year"] = year or pending.get("year")
        elif pending is not None and not pending.get("institution"):
            pending["institution"] = value
            pending["year"] = pending.get("year") or year
        else:
            push()
            pending = {"degree": value, "institution": "", "year": year, "eqf_level": None}

        if len(results) >= limit:
            break

    push()
    return results[:limit]


def split_sections(text: str) -> dict[str, str]:
    """Découpe grossière par rubriques courantes (FR/ES/EN)."""
    headings = {
        "experience": [
            "experience", "experiences", "parcours", "carriere", "emploi",
            "vie professionnelle", "experiencia", "experiencias", "trayectoria",
            "work experience", "professional experience", "employment", "postes",
        ],
        "education": [
            "formation", "formations", "education", "etudes", "diplomes",
            "cursus", "formacion", "estudios", "academic background",
            "education and training", "scolarite",
        ],
        "skills": [
            "competences", "competencias", "skills", "aptitudes", "savoir-faire",
            "technical skills", "core competencies", "core competences", "key skills",
            "skills & tools", "tools",
        ],
        "languages": ["langues", "idiomas", "languages"],
    }
    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current = "header"
    sections[current] = []
    for line in lines:
        norm = taxonomy.normalize_text(line).strip(" :")
        matched = None
        if norm and len(norm) < 45 and not _is_bullet(line):
            for key, words in headings.items():
                if any(norm.startswith(word) for word in words):
                    matched = key
                    break
        if matched:
            current = matched
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}
