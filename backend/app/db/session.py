"""Session SQLAlchemy et initialisation de la base.

En développement, `create_all` est utilisé pour un démarrage immédiat.
En staging/production, les migrations Alembic sont la seule source de vérité.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

connect_args: dict = {}
if settings.is_sqlite:
    # timeout élevé = on attend le verrou au lieu d'échouer ("database is locked").
    connect_args = {"check_same_thread": False, "timeout": 30}

engine: Engine = create_engine(
    settings.database_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=40,
    pool_timeout=60,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover - dialecte
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Crée les tables manquantes (développement/tests uniquement)."""
    from app.db import models  # noqa: F401  (enregistre les modèles)

    from app.db.base import Base

    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
