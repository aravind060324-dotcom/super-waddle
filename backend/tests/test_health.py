"""Phase 0 — health endpoint smoke tests."""

from app.main import app
from app.schemas.response import DISCLAIMER_DEFAULT, ResponsePayload, ResponseType
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_ok():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in ("ok", "degraded")
    assert body["services"]["api"] == "ok"
    assert "llm" in body["services"]
    assert "index" in body["services"]
    assert "embeddings" in body["services"]


def test_root_exposes_disclaimer():
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["disclaimer"] == DISCLAIMER_DEFAULT


def test_gate_endpoint_advisory():
    res = client.post("/gate", json={"text": "Should I invest in this fund?"})
    assert res.status_code == 200
    body = res.json()
    assert body["blocked"] is True
    assert body["intent"] == "ADVISORY"
    assert body["response"]["type"] == "refusal"
    assert body["response"]["citation"]["url"]


def test_response_payload_schema():
    payload = ResponsePayload(
        thread_id="t-1",
        type=ResponseType.ANSWER,
        text="The expense ratio is stated in the factsheet.",
        citation={"url": "https://example.com/factsheet", "label": "AMC"},
        last_updated="2026-01-01",
    )
    data = payload.model_dump(mode="json")
    assert data["type"] == "answer"
    assert data["disclaimer"] == DISCLAIMER_DEFAULT
    assert data["citation"]["url"]
