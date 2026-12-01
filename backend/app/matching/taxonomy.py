"""Taxonomie métier finance/comptabilité — FR / ES / EN.

Source unique de vérité pour :
- la normalisation des compétences (matching) ;
- l'extraction heuristique depuis un CV ou une annonce ;
- le mode `mock` (tests sans LLM).

Chaque clé canonique est en anglais (langage pivot), avec ses alias.
"""

from __future__ import annotations

import re
import unicodedata

# --------------------------------------------------------------------------- #
# Compétences finance / comptabilité
# --------------------------------------------------------------------------- #
SKILL_CATALOG: dict[str, list[str]] = {
    "general ledger": [
        "general ledger", "comptabilite generale", "contabilidad general", "grand livre",
        "libro mayor", "gl accounting", "tenue de comptabilite",
    ],
    "accounts payable": [
        "accounts payable", "comptabilite fournisseurs", "cuentas a pagar",
        "fournisseurs", "proveedores", "ap accountant", "factures fournisseurs",
    ],
    "accounts receivable": [
        "accounts receivable", "comptabilite clients", "cuentas a cobrar",
        "clients", "clientes", "ar accountant", "recouvrement", "cobros",
    ],
    "bank reconciliation": [
        "bank reconciliation", "rapprochement bancaire", "conciliacion bancaria",
        "conciliacion de bancos", "reconciliation bancaire",
    ],
    "month end close": [
        "month end close", "cloture mensuelle", "cierre mensual", "month-end",
        "cloture comptable", "cierre contable", "period end close",
    ],
    "annual accounts": [
        "annual accounts", "comptes annuels", "cuentas anuales", "bilan",
        "balance sheet", "balance general", "estados contables",
    ],
    "consolidation": [
        "consolidation", "consolidacion", "consolidated accounts", "cuentas consolidadas",
        "comptes consolides",
    ],
    "ifrs": ["ifrs", "niif", "normes internationales", "normas internacionales"],
    "spanish gaap": [
        "pgc", "plan general contable", "plan general de contabilidad",
        "normativa contable espanola", "pgc espanol",
    ],
    "french gaap": ["pcg", "plan comptable general", "normes comptables francaises"],
    "vat": ["vat", "tva", "iva", "taxe sur la valeur ajoutee", "impuesto sobre el valor anadido"],
    "corporate tax": [
        "corporate tax", "impot sur les societes", "impuesto de sociedades",
        "is", "impuesto sobre beneficios",
    ],
    "payroll": ["payroll", "paie", "nominas", "nomina", "gestion de la paie"],
    "management accounting": [
        "management accounting", "comptabilite analytique", "contabilidad analitica",
        "cost accounting", "comptabilite de gestion",
    ],
    "budgeting": ["budgeting", "budget", "presupuesto", "presupuestos", "elaboration budgetaire"],
    "forecasting": ["forecasting", "previsions", "previsiones", "forecast", "previsionnel"],
    "variance analysis": [
        "variance analysis", "analyse des ecarts", "analisis de desviaciones",
        "ecart budgetaire", "desviaciones",
    ],
    "cost control": ["cost control", "controle des couts", "control de costes", "maitrise des couts"],
    "internal audit": ["internal audit", "audit interne", "auditoria interna"],
    "external audit": ["external audit", "audit externe", "auditoria externa", "commissariat aux comptes"],
    "financial reporting": [
        "financial reporting", "reporting financiero", "reporting financier",
        "reporting mensuel", "informes financieros",
    ],
    "cash management": ["cash management", "tresorerie", "tesoreria", "gestion de tresorerie"],
    "cash flow": ["cash flow", "flux de tresorerie", "flujo de caja", "flujos de efectivo"],
    "fixed assets": ["fixed assets", "immobilisations", "inmovilizado", "activos fijos"],
    "intercompany": ["intercompany", "intragroupe", "intragrupo", "intercos", "intercompany reconciliation"],
    "erp": ["erp", "sistema erp", "progiciel de gestion"],
    "financial statements": [
        "financial statements", "etats financiers", "estados financieros",
        "compte de resultat", "cuenta de resultados", "income statement", "p&l",
    ],
    "kpi reporting": ["kpi", "dashboards", "tableaux de bord", "cuadro de mando", "indicadores"],
    "sox": ["sox", "sarbanes-oxley", "controle interne", "control interno"],
    "transfer pricing": ["transfer pricing", "prix de transfert", "precios de transferencia"],
    "invoicing": ["invoicing", "facturation", "facturacion", "facturas"],
    "credit control": ["credit control", "gestion des impayes", "gestion de cobros", "credit management"],
    "inventory": ["inventory", "stocks", "inventario", "valorisation des stocks"],
    "process improvement": [
        "process improvement", "amelioration continue", "mejora continua",
        "optimisation des processus", "optimizacion de procesos",
    ],
}

# --------------------------------------------------------------------------- #
# Logiciels
# --------------------------------------------------------------------------- #
SOFTWARE_CATALOG: dict[str, list[str]] = {
    "SAP": ["sap", "sap fi", "sap co", "sap erp", "sap s/4hana", "sap r/3"],
    "Oracle": ["oracle", "oracle financials", "oracle erp", "oracle fusion"],
    "Sage": ["sage", "sage 100", "sage x3", "sage 50"],
    "Excel": ["excel", "microsoft excel", "hojas de calculo", "tableur"],
    "Power BI": ["power bi", "powerbi"],
    "Odoo": ["odoo"],
    "A3": ["a3", "a3 erp", "a3con", "a3 nom"],
    "Navision": ["navision", "microsoft dynamics nav"],
    "Dynamics 365": ["dynamics 365", "dynamics ax", "microsoft dynamics"],
    "Tableau": ["tableau", "tableau software"],
    "Hyperion": ["hyperion", "oracle hyperion", "hfm"],
    "Anaplan": ["anaplan"],
    "Cegid": ["cegid"],
    "Quadra": ["quadra"],
    "Wolters Kluwer": ["wolters kluwer", "a3 software"],
    "Concur": ["concur", "sap concur"],
    "Google Sheets": ["google sheets", "google spreadsheet"],
    "VBA": ["vba", "visual basic for applications", "macros excel"],
    "Python": ["python", "pandas"],
    "SQL": ["sql", "requetes sql", "consultas sql"],
    "Salesforce": ["salesforce"],
}

# --------------------------------------------------------------------------- #
# Langues
# --------------------------------------------------------------------------- #
LANGUAGE_CATALOG: dict[str, list[str]] = {
    "fr": ["francais", "français", "french", "frances", "francés", "langue francaise"],
    "es": ["espagnol", "espanol", "español", "spanish", "castellano", "castilian"],
    "en": ["anglais", "english", "ingles", "inglés"],
    "de": ["allemand", "aleman", "alemán", "german", "deutsch"],
    "it": ["italien", "italiano", "italian"],
    "pt": ["portugais", "portugues", "português", "portuguese"],
    "ca": ["catalan", "catalán", "catala"],
    "nl": ["neerlandais", "neerlandés", "dutch", "flamand", "vlaams"],
}

LANGUAGE_LABELS = {
    "fr": "Français",
    "es": "Espagnol",
    "en": "Anglais",
    "de": "Allemand",
    "it": "Italien",
    "pt": "Portugais",
    "ca": "Catalan",
    "nl": "Néerlandais",
}

CEFR_ORDER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6, "native": 7}

# --------------------------------------------------------------------------- #
# Séniorité
# --------------------------------------------------------------------------- #
SENIORITY_RANK = {
    "intern": 0,
    "junior": 1,
    "mid": 2,
    "senior": 3,
    "lead": 4,
    "manager": 5,
    "director": 6,
}

SENIORITY_PATTERNS: list[tuple[str, list[str]]] = [
    ("director", ["director financiero", "directeur financier", "cfo", "chief financial officer", "directeur administratif et financier", "daf"]),
    ("manager", ["responsable", "manager", "jefe", "head of", "gerente", "responsable administratif"]),
    ("lead", ["team lead", "lead", "supervisor", "coordinador", "coordinateur"]),
    ("senior", ["senior", "senior accountant", "experimente", "experimentado"]),
    ("junior", ["junior", "debutant", "becario", "trainee", "graduate"]),
    ("intern", ["stage", "internship", "practicas", "alternance", "apprenti", "apprentice"]),
]

# --------------------------------------------------------------------------- #
# Secteurs
# --------------------------------------------------------------------------- #
SECTOR_CATALOG: dict[str, list[str]] = {
    "accounting": ["cabinet comptable", "asesoria", "accounting firm", "expertise comptable", "gestoria"],
    "audit": ["audit", "auditoria", "big four", "commissariat aux comptes"],
    "finance": ["finance", "finanzas", "financial services", "servicios financieros"],
    "tax": ["fiscalite", "fiscalidad", "tax", "impuestos"],
    "controlling": ["controlling", "control de gestion", "control de gestion", "controle de gestion"],
    "industry": ["industria", "industrie", "manufacturing", "industrial"],
    "services": ["servicios", "services", "bpo", "outsourcing", "externalisation"],
    "banking": ["banco", "banque", "banking", "banca"],
    "insurance": ["seguros", "assurance", "insurance"],
    "real_estate": ["inmobiliaria", "immobilier", "real estate"],
    "tech": ["tecnologia", "technology", "software", "saas"],
}

REMOTE_PATTERNS: list[tuple[str, list[str]]] = [
    ("remote", ["teletrabajo", "100% remoto", "full remote", "remote", "a distancia", "teletravail"]),
    ("hybrid", ["hibrido", "hybride", "hybrid", "mixto", "2 dias remoto", "partiel"]),
    ("onsite", ["presencial", "presentiel", "onsite", "on-site", "en oficina"]),
]

CONTRACT_PATTERNS: list[tuple[str, list[str]]] = [
    ("indefinido", ["indefinido", "cdi", "contrato indefinido", "permanent"]),
    ("temporal", ["temporal", "cdd", "contrato temporal", "fixed term", "interim"]),
    ("autonomo", ["autonomo", "freelance", "autonomo", "freelancer"]),
    ("practicas", ["practicas", "stage", "internship", "beca"]),
    ("formacion", ["formacion", "alternance", "apprentissage", "contrato de formacion"]),
]

FRENCH_STRONG_PATTERNS = [
    "frances obligatorio", "francais obligatoire", "french required", "frances imprescindible",
    "niveau francais", "niveau de francais", "frances b2", "francais b2", "frances c1",
    "francais c1", "fluent french", "french speaker", "hablante de frances",
]

FRENCH_SOFT_PATTERNS = [
    "frances", "français", "french", "francophone", "francoparlante", "langue francaise",
    "valoramos el frances", "frances deseable", "french is a plus",
]


# --------------------------------------------------------------------------- #
# Normalisation
# --------------------------------------------------------------------------- #
def normalize_text(text: str) -> str:
    """Minuscules, sans accents, espaces compactés."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    stripped = stripped.replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", stripped.lower()).strip()


def _alias_index(catalog: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Liste (alias normalisé, clé canonique), triée par longueur décroissante."""
    pairs: list[tuple[str, str]] = []
    for canonical, aliases in catalog.items():
        pairs.append((normalize_text(canonical), canonical))
        for alias in aliases:
            pairs.append((normalize_text(alias), canonical))
    pairs.sort(key=lambda p: len(p[0]), reverse=True)
    return pairs


_SKILL_INDEX = _alias_index(SKILL_CATALOG)
_SOFTWARE_INDEX = _alias_index(SOFTWARE_CATALOG)
_LANGUAGE_INDEX = _alias_index(LANGUAGE_CATALOG)
_SECTOR_INDEX = _alias_index(SECTOR_CATALOG)


def _find_canonical(text_norm: str, index: list[tuple[str, str]]) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for alias, canonical in index:
        if len(alias) < 3:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
        if re.search(pattern, text_norm):
            if canonical not in seen:
                seen.add(canonical)
                found.append(canonical)
    return found


def extract_skills(text: str) -> list[str]:
    return _find_canonical(normalize_text(text), _SKILL_INDEX)


def extract_software(text: str) -> list[str]:
    return _find_canonical(normalize_text(text), _SOFTWARE_INDEX)


def extract_languages(text: str) -> list[str]:
    return _find_canonical(normalize_text(text), _LANGUAGE_INDEX)


def extract_sectors(text: str) -> list[str]:
    return _find_canonical(normalize_text(text), _SECTOR_INDEX)


def canonical_skill(term: str) -> str | None:
    norm = normalize_text(term)
    for alias, canonical in _SKILL_INDEX:
        if norm == alias:
            return canonical
    return None


def canonical_software(term: str) -> str | None:
    norm = normalize_text(term)
    for alias, canonical in _SOFTWARE_INDEX:
        if norm == alias:
            return canonical
    return None


def detect_seniority(text: str) -> str | None:
    norm = normalize_text(text)
    for label, patterns in SENIORITY_PATTERNS:
        for pattern in patterns:
            if normalize_text(pattern) in norm:
                return label
    return None


def detect_remote(text: str) -> str | None:
    norm = normalize_text(text)
    for label, patterns in REMOTE_PATTERNS:
        for pattern in patterns:
            if normalize_text(pattern) in norm:
                return label
    return None


def detect_contract(text: str) -> str | None:
    norm = normalize_text(text)
    for label, patterns in CONTRACT_PATTERNS:
        for pattern in patterns:
            if normalize_text(pattern) in norm:
                return label
    return None


def french_requirement_level(text: str) -> tuple[bool, bool]:
    """Retourne (required, desired)."""
    norm = normalize_text(text)
    required = any(normalize_text(p) in norm for p in FRENCH_STRONG_PATTERNS)
    desired = required or any(normalize_text(p) in norm for p in FRENCH_SOFT_PATTERNS)
    return required, desired


def detect_language_of_posting(text: str) -> str:
    norm = normalize_text(text)
    markers = {
        "es": ["el/la", "buscamos", "requisitos", "ofrecemos", "experiencia", "funciones", "empresa"],
        "fr": ["nous recherchons", "vous", "poste", "missions", "profil", "entreprise", "cdi"],
        "en": ["we are looking", "requirements", "responsibilities", "you will", "about us"],
    }
    scores = {lang: sum(1 for m in ms if m in norm) for lang, ms in markers.items()}
    return max(scores, key=scores.get) if max(scores.values()) > 0 else "other"


def level_at_least(actual: str | None, required: str | None) -> bool:
    if not required:
        return True
    if not actual:
        return False
    return CEFR_ORDER.get(actual.lower(), 0) >= CEFR_ORDER.get(required.lower(), 0)
