"""Tests for LLM configuration resolution in server/config.py."""

from __future__ import annotations

from unittest.mock import Mock

from server import config


def test_db_disabled_overrides_env(monkeypatch):
    monkeypatch.setattr("server.database.get_setting", Mock(side_effect=lambda key: "false" if key == "llm_enabled" else None))
    monkeypatch.setenv("IPANIC_LLM_ENABLED", "true")
    monkeypatch.setenv("IPANIC_LLM_API_KEY", "env-key")

    assert config.get_llm_service() is None


def test_env_fallback_builds_service(monkeypatch):
    monkeypatch.setattr("server.database.get_setting", Mock(return_value=None))
    monkeypatch.setenv("IPANIC_LLM_ENABLED", "true")
    monkeypatch.setenv("IPANIC_LLM_PROVIDER", "openai")
    monkeypatch.setenv("IPANIC_LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("IPANIC_LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("IPANIC_LLM_API_KEY", "env-key")
    monkeypatch.setenv("IPANIC_LLM_TIMEOUT_SECONDS", "18")

    service = config.get_llm_service()
    assert service is not None
    assert service.config.provider == "openai"
    assert service.config.model == "gpt-4o-mini"
    assert service.config.base_url == "https://api.openai.com/v1"
    assert service.config.timeout_seconds == 18.0
