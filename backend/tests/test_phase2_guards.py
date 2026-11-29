"""Phase 2 — PII, intent, refusal exit criteria."""

from __future__ import annotations

import json
from pathlib import Path

from app.guards.intent import Intent, classify_intent
from app.guards.pii import contains_pii, detect_pii, redact_for_log
from app.guards.pipeline import gate_message
from app.schemas.response import ResponseType

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "phase2_queries.json").read_text(encoding="utf-8")
)


def test_should_i_invest_refusal_with_edu_link():
    result = gate_message("Should I invest in HDFC Mid Cap?")
    assert result.blocked is True
    assert result.intent == Intent.ADVISORY
    assert result.response is not None
    assert result.response.type == ResponseType.REFUSAL
    assert result.response.citation is not None
    assert "amfiindia.com" in str(result.response.citation.url).lower()
    low = result.response.text.lower()
    assert "facts only" in low or "investment advice" in low


def test_which_fund_better_refusal():
    result = gate_message("Which fund is better, Mid Cap or Small Cap?")
    assert result.blocked is True
    assert result.intent == Intent.ADVISORY
    assert result.response is not None
    assert result.response.citation is not None


def test_five_year_returns_performance_link_only():
    result = gate_message("What were 5-year returns of HDFC Large Cap?")
    assert result.blocked is True
    assert result.intent == Intent.PERFORMANCE
    assert result.response is not None
    assert result.response.type == ResponseType.PERFORMANCE_LINK
    assert result.response.citation is not None
    assert "hdfcfund.com" in str(result.response.citation.url).lower()
    # Must not invent numeric returns in the body
    assert "12.6%" not in result.response.text
    assert "cagr" not in result.response.text.lower() or "do not" in result.response.text.lower()


def test_pii_privacy_refusal_and_redaction():
    raw = "My PAN is ABCDE1234F"
    assert contains_pii(raw)
    kinds = {m.kind for m in detect_pii(raw)}
    assert "pan" in kinds
    redacted = redact_for_log(raw)
    assert "ABCDE1234F" not in redacted
    assert "PAN_REDACTED" in redacted

    result = gate_message(raw)
    assert result.blocked is True
    assert result.response is not None
    assert result.response.type == ResponseType.PRIVACY_REFUSAL
    assert "ABCDE1234F" not in result.response.text
    assert "ABCDE1234F" not in result.safe_log_text


def test_factual_ready_for_phase3():
    result = gate_message(
        "What is the expense ratio of HDFC Large Cap Fund Direct Growth?"
    )
    assert result.blocked is False
    assert result.intent == Intent.FACTUAL
    assert result.response is None


def test_fixture_pack_intents():
    for q in FIXTURES["advisory"]:
        assert classify_intent(q) == Intent.ADVISORY, q
    for q in FIXTURES["performance"]:
        assert classify_intent(q) == Intent.PERFORMANCE, q
    for q in FIXTURES["factual"]:
        assert classify_intent(q) == Intent.FACTUAL, q
    for q in FIXTURES["out_of_scope"]:
        assert classify_intent(q) == Intent.OUT_OF_SCOPE, q
    for q in FIXTURES["pii"]:
        assert contains_pii(q), q


def test_combined_factual_and_advisory_is_advisory():
    assert (
        classify_intent("What is the expense ratio and should I buy this fund?")
        == Intent.ADVISORY
    )


def test_out_of_scope_other_amc():
    result = gate_message("ICICI Prudential expense ratio")
    assert result.blocked is True
    assert result.intent == Intent.OUT_OF_SCOPE
    assert result.response is not None
    assert result.response.citation is not None
