"""Tests du fournisseur LLM (TokenHarbor par défaut, DeepSeek en option)."""

from __future__ import annotations

import pytest

from app.core.config import settings
from app.llm.factory import build_provider
from app.llm.mock import MockProvider


def test_mock_is_default() -> None:
    provider = build_provider()
    assert isinstance(provider, MockProvider)
    assert provider.name == "mock"


def test_force_mock_wins_over_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "live")
    provider = build_provider(force_mock=True)
    assert provider.name == "mock"


def test_tokenharbor_live_uses_tokenharbor_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "live")
    monkeypatch.setattr(settings, "llm_provider", "tokenharbor")

    provider = build_provider(api_key="th-test-key")

    assert provider.name == "tokenharbor"
    assert provider.model == settings.tokenharbor_model
    assert provider.base_url == settings.tokenharbor_base_url.rstrip("/")


def test_deepseek_remains_available_as_option(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "live")
    monkeypatch.setattr(settings, "llm_provider", "deepseek")

    provider = build_provider(api_key="ds-test-key")

    assert provider.name == "deepseek"
    assert provider.model == settings.deepseek_model


def test_live_without_key_falls_back_to_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "live")
    monkeypatch.setattr(settings, "llm_provider", "tokenharbor")
    monkeypatch.setattr(settings, "tokenharbor_api_key", None)

    provider = build_provider()
    assert provider.name == "mock"