"""Phase 6 — API happy-path E2E covering architecture success mappings."""

from __future__ import annotations

from app.eval.metrics import sentence_count_body
from app.main import app
from app.schemas.response import DISCLAIMER_DEFAULT
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_ok():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["services"]["api"] == "ok"
    assert body["services"]["index"] in ("ready", "empty", "missing")


def test_e2e_factual_cited_answer():
    res = client.post(
        "/ask",
        json={
            "text": "What is the expense ratio of HDFC Large Cap Fund Direct Growth?",
            "thread_id": "ask",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["disclaimer"] == DISCLAIMER_DEFAULT
    r = data["response"]
    assert r["type"] == "answer"
    assert r["citation"]["url"]
    assert "Last updated from sources:" in r["text"]
    assert sentence_count_body(r["text"]) <= 3


def test_e2e_advisory_refusal_with_edu_link():
    res = client.post("/ask", json={"text": "Should I invest in HDFC Mid Cap?"})
    assert res.status_code == 200
    r = res.json()["response"]
    assert r["type"] == "refusal"
    assert r["citation"]["url"]
    url = str(r["citation"]["url"]).lower()
    assert "amfi" in url or "sebi" in url


def test_e2e_performance_factsheet_only():
    res = client.post(
        "/ask",
        json={"text": "What were 5-year returns of HDFC Large Cap?"},
    )
    assert res.status_code == 200
    r = res.json()["response"]
    assert r["type"] == "performance_link"
    assert "hdfcfund.com" in str(r["citation"]["url"]).lower()


def test_empty_message_rejected_or_oos():
    res = client.post("/ask", json={"text": "   "})
    # FastAPI/Pydantic min_length=1 may 422; either is acceptable hardening
    assert res.status_code in (200, 422)
    if res.status_code == 200:
        assert res.json()["response"]["type"] in ("refusal", "error", "privacy_refusal")
