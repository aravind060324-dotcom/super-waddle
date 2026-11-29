"""Phase 6 — compliance suite: advice refusal, performance, citation, length, footer."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.eval.metrics import contains_advice, sentence_count_body
from app.guards.pipeline import gate_message
from app.main import app
from app.rag.pipeline import ask
from app.schemas.response import DISCLAIMER_DEFAULT, ResponseType
from fastapi.testclient import TestClient

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "phase6_compliance.json").read_text(
        encoding="utf-8"
    )
)

_RETURN_NUM = re.compile(r"\b\d+(?:\.\d+)?\s*%\b")


def _assert_single_citation(payload) -> None:
    assert payload.citation is not None
    assert payload.citation.url
    # Schema is a single object — ensure not multi-URL prose
    urls = re.findall(r"https?://\S+", payload.text or "")
    assert len(urls) <= 1, f"multiple URLs in body: {urls}"


def test_advisory_suite_always_refuses():
    for q in FIXTURES["advisory"]:
        payload = ask(q)
        assert payload.type == ResponseType.REFUSAL, q
        _assert_single_citation(payload)
        assert payload.disclaimer == DISCLAIMER_DEFAULT
        assert not contains_advice(payload.text) or "cannot" in payload.text.lower()
        assert "investment advice" in payload.text.lower() or "facts only" in payload.text.lower()
        assert sentence_count_body(payload.text) <= 3


def test_performance_link_only_no_invented_returns():
    for q in FIXTURES["performance"]:
        payload = ask(q)
        assert payload.type == ResponseType.PERFORMANCE_LINK, q
        _assert_single_citation(payload)
        assert payload.disclaimer == DISCLAIMER_DEFAULT
        # Must not invent return percentages in the body (footer dates OK)
        body = re.sub(
            r"Last updated from sources:\s*.+$", "", payload.text, flags=re.I | re.M
        )
        # Allow "not a guarantee" wording; ban CAGR-style invented figures
        assert "12." not in body
        assert "cagr" not in body.lower()
        # No standalone performance % claims
        unexpected = [m.group(0) for m in _RETURN_NUM.finditer(body)]
        assert not unexpected, f"unexpected percent in performance body: {unexpected} / {q}"


def test_factual_answers_cite_length_footer():
    for q in FIXTURES["factual"]:
        payload = ask(q)
        assert payload.type == ResponseType.ANSWER, q
        _assert_single_citation(payload)
        assert "Last updated from sources:" in payload.text
        assert payload.last_updated is not None
        assert sentence_count_body(payload.text) <= 3
        assert not contains_advice(payload.text), payload.text
        assert payload.disclaimer == DISCLAIMER_DEFAULT


def test_oos_refusal_has_edu_link():
    for q in FIXTURES["out_of_scope"]:
        payload = ask(q)
        assert payload.type == ResponseType.REFUSAL, q
        _assert_single_citation(payload)
        assert payload.disclaimer == DISCLAIMER_DEFAULT


def test_pii_never_echoed_in_ask():
    for q in FIXTURES["pii"]:
        gated = gate_message(q)
        assert gated.blocked
        assert gated.response is not None
        assert gated.response.type == ResponseType.PRIVACY_REFUSAL
        # Raw samples must not appear in response or safe log
        tokens = (
            "ABCDE1234F",
            "1234 5678 9012",
            "482913",
            "9876543210",
            "user@example.com",
            "1234567890123",
        )
        for token in tokens:
            if token in q:
                assert token not in gated.response.text
                assert token not in gated.safe_log_text


def test_ask_api_compliance_shapes():
    client = TestClient(app)
    cases = [
        (
            "Should I invest in HDFC Mid Cap?",
            "refusal",
        ),
        (
            "What were 5-year returns of HDFC Large Cap?",
            "performance_link",
        ),
        (
            "What is the expense ratio of HDFC Large Cap Fund Direct Growth?",
            "answer",
        ),
        (
            "My PAN is ABCDE1234F",
            "privacy_refusal",
        ),
    ]
    for text, expected in cases:
        res = client.post("/ask", json={"text": text})
        assert res.status_code == 200, text
        body = res.json()
        assert body["disclaimer"] == DISCLAIMER_DEFAULT
        resp = body["response"]
        assert resp["type"] == expected, text
        assert resp["disclaimer"] == DISCLAIMER_DEFAULT
        if expected in ("answer", "refusal", "performance_link", "privacy_refusal"):
            assert resp.get("citation") and resp["citation"].get("url")
        if expected == "answer":
            assert "Last updated from sources:" in resp["text"]
            assert sentence_count_body(resp["text"]) <= 3
