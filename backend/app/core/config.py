"""Configuration centralisée (pydantic-settings).

Toutes les valeurs proviennent de l'environnement ou du fichier `.env`.
Aucune clé n'est jamais exposée au frontend : ce module n'est importé que
côté serveur.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- Application ----
    app_name: str = "JOBHUNTER AI SPAIN"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_secret_key: str = "dev-secret-change-me-please-use-a-long-random-value"
    app_encryption_key: str = ""

    # ---- Base de données ----
    database_url: str = "sqlite:///./var/jobhunter.db"
    redis_url: str | None = None

    # ---- Stockage ----
    storage_dir: Path = Field(default=Path("./var/storage"))
    upload_max_mb: int = 10

    # ---- CORS ----
    cors_origins: str = "http://localhost:3000"

    # ---- LLM ----
    llm_mode: Literal["mock", "live"] = "mock"
    # Fournisseur actif en mode live : tokenharbor (défaut) ou deepseek.
    llm_provider: Literal["tokenharbor", "deepseek"] = "tokenharbor"

    # TokenHarbor (passerelle compatible OpenAI)
    tokenharbor_api_key: str | None = None
    tokenharbor_base_url: str = "https://tokenharbor.ai/v1"
    tokenharbor_model: str = "deepseek-v4.1-flash:free"
    tokenharbor_max_tokens_per_run: int = 300_000
    tokenharbor_monthly_budget_usd: float = 15.0

    # DeepSeek (option de repli, également compatible OpenAI)
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    deepseek_max_tokens_per_run: int = 120_000
    deepseek_monthly_budget_usd: float = 15.0
    llm_timeout_seconds: int = 90
    llm_max_retries: int = 3
    llm_max_output_tokens: int = 16000

    # ---- Agents ----
    max_ats_cycles: int = 3
    max_qc_retries: int = 1
    ats_target_score: int = 80
    max_jobs_per_run: int = 40
    max_documents_per_run: int = 3

    # ---- Auth ----
    access_token_expire_minutes: int = 720
    search_max_daily_runs: int = 3

    # ---- Collecte / sources officielles (optionnel) ----
    france_travail_client_id: str | None = None
    france_travail_client_secret: str | None = None

    # Adzuna (agrégateur d'offres, couvre l'Espagne, dont les ETT). Clés gratuites.
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_country: str = "es"

    # ---- Notifications / n8n ----
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "noreply@jobhunter.local"
    n8n_webhook_url: str | None = None
    n8n_api_key: str | None = None

    @field_validator("storage_dir", mode="after")
    @classmethod
    def _absolute_storage(cls, v: Path) -> Path:
        return v if v.is_absolute() else (BASE_DIR / v).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def use_live_llm(self) -> bool:
        return self.llm_mode == "live"

    def ensure_dirs(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("cv", "documents", "tmp"):
            (self.storage_dir / sub).mkdir(parents=True, exist_ok=True)
        if self.is_sqlite:
            # SQLite ne crée pas le dossier parent de la base : on le prépare.
            url = make_url(self.database_url)
            if url.database and url.database != ":memory:":
                Path(url.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
