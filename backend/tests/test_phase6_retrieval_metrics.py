"""Phase 6 — retrieval quality gates (chunkingstrategy §11)."""

from __future__ import annotations

import json
from pathlib import Path

from app.eval.metrics import (
    METRIC_TARGETS,
    audit_index_quality,
    evaluate_answer_support,
    evaluate_retrieval_golden,
)

GOLDEN = json.loads(
    (Path(__file__).parent / "fixtures" / "phase6_retrieval_golden.json").read_text(
        encoding="utf-8"
    )
)


def test_index_audit_coverage_and_dup_rate():
    report = audit_index_quality()
    assert report["dup_rate"] == METRIC_TARGETS["dup_rate"]
    assert report["multi_scheme_topic"] == {}
    assert report["coverage_complete"] is True
    assert report["stats"]["orphan_parents"] == 0
    assert report["ok"], report["errors"]


def test_retrieval_precision_scheme_topic_gates():
    result = evaluate_retrieval_golden(GOLDEN["factual"])
    assert result["n"] >= 10
    assert result["precision_at_5"] >= METRIC_TARGETS["precision_at_5"], result
    assert result["scheme_accuracy_at_1"] >= METRIC_TARGETS["scheme_accuracy_at_1"], result
    assert result["topic_accuracy_at_1"] >= METRIC_TARGETS["topic_accuracy_at_1"], result
    assert result["meets_targets"], result


def test_answer_support_rate_gate():
    # Use a subset that must produce ANSWER payloads
    cases = [
        c
        for c in GOLDEN["factual"]
        if c["topic"] in ("expense_ratio", "exit_load", "min_sip", "riskometer", "benchmark")
    ][:10]
    result = evaluate_answer_support(cases)
    assert result["answer_support_rate"] >= METRIC_TARGETS["answer_support_rate"], result
    assert result["meets_target"], result["failures"]
