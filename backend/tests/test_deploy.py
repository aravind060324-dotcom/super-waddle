"""Deployment plan — production config hardening & health contract."""

from __future__ import annotations

import os

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    # Restore test defaults after production-oriented cases
    os.environ["APP_ENV"] = "development"
    os.environ["SERVE_FRONTEND"] = "false"


def test_health_includes_embeddings():
    from app.main import app

    res = TestClient(app).get("/health")
    assert res.status_code == 200
    body = res.json()
    assert "embeddings" in body["services"]
    assert body["services"]["embeddings"] in {
        "ready",
        "fallback",
        "missing",
        "corrupt",
    }


def test_production_rejects_cors_wildcard(clear_settings_cache):
    s = Settings(
        app_env="production",
        cors_origins="*",
        llm_api_key="test-key",
        allow_fallback_embeddings=True,
        disclaimer="Facts-only. No investment advice.",
    )
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        s.validate_startup()


def test_production_allows_vercel_cors_regex(clear_settings_cache, monkeypatch):
    monkeypatch.setattr(Settings, "index_status", lambda self: "ready")
    monkeypatch.setattr(Settings, "embedding_status", lambda self: "ready")
    s = Settings(
        app_env="production",
        cors_origins="",
        cors_origin_regex=r"https://.*\.vercel\.app",
        llm_api_key="test-key",
        allow_fallback_embeddings=True,
        disclaimer="Facts-only. No investment advice.",
    )
    warnings = s.validate_startup()
    assert isinstance(warnings, list)


def test_production_requires_llm_unless_allow_offline(clear_settings_cache):
    s = Settings(
        app_env="production",
        cors_origins="https://app.example.com",
        llm_api_key="",
        allow_offline_llm=False,
        allow_fallback_embeddings=True,
        disclaimer="Facts-only. No investment advice.",
    )
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        s.validate_startup()


def test_production_allows_offline_llm_escape(clear_settings_cache, monkeypatch):
    monkeypatch.setattr(
        Settings,
        "index_status",
        lambda self: "ready",
    )
    monkeypatch.setattr(
        Settings,
        "embedding_status",
        lambda self: "ready",
    )
    s = Settings(
        app_env="production",
        cors_origins="https://app.example.com",
        llm_api_key="",
        allow_offline_llm=True,
        allow_fallback_embeddings=True,
        disclaimer="Facts-only. No investment advice.",
    )
    warnings = s.validate_startup()
    assert any("OFFLINE" in w or "extractive" in w for w in warnings)


def test_disclaimer_must_not_drift(clear_settings_cache):
    s = Settings(
        app_env="development",
        disclaimer="Something else",
    )
    with pytest.raises(ValueError, match="DISCLAIMER"):
        s.validate_startup()


def test_docs_disabled_in_production(clear_settings_cache, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("ALLOW_FALLBACK_EMBEDDINGS", "true")
    monkeypatch.setenv("ALLOW_OFFLINE_LLM", "true")
    monkeypatch.setenv("SERVE_FRONTEND", "false")
    get_settings.cache_clear()

    # Bypass index hard-fail for environments without a committed index.
    monkeypatch.setattr(Settings, "index_status", lambda self: "ready")
    monkeypatch.setattr(Settings, "embedding_status", lambda self: "ready")
    get_settings.cache_clear()

    prod_app = create_app()
    client = TestClient(prod_app)
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    root = client.get("/")
    assert root.status_code == 200
    assert "docs" not in root.json()


def test_root_still_json_when_not_serving_frontend():
    from app.main import app
    from app.schemas.response import DISCLAIMER_DEFAULT

    res = TestClient(app).get("/")
    assert res.status_code == 200
    assert res.json()["disclaimer"] == DISCLAIMER_DEFAULT
    assert res.json()["ask"] == "/ask"
