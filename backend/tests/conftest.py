"""Fixtures pytest — base SQLite isolée et client FastAPI authentifié."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path
from typing import Iterator

# L'environnement doit être fixé AVANT tout import de `app.*`.
_TMP = Path(tempfile.mkdtemp(prefix="jobhunter-tests-"))
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LLM_MODE", "mock")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("STORAGE_DIR", str(_TMP / "storage"))
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-not-for-production-0123456789")
os.environ.setdefault("APP_ENCRYPTION_KEY", "")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_database() -> Iterator[None]:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def user_credentials() -> dict[str, str]:
    suffix = uuid.uuid4().hex[:8]
    return {
        "email": f"user-{suffix}@example.es",
        "password": "mot-de-passe-solide-123",
        "full_name": "Utilisateur Test",
    }


@pytest.fixture
def auth_headers(client: TestClient, user_credentials: dict[str, str]) -> dict[str, str]:
    response = client.post("/api/v1/auth/register", json=user_credentials)
    assert response.status_code == 201, response.text
    login = client.post(
        "/api/v1/auth/login",
        data={"username": user_credentials["email"], "password": user_credentials["password"]},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}