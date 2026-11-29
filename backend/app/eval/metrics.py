"""Retrieval & answer quality metrics (chunkingstrategy §11 / Phase 6)."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from app.config import Settings, get_settings
from app.ingest.config_chunking import REQUIRED_TOPICS
from app.ingest.validate import validate_chunks
from app.rag.detect import detect_query_signals
from app.rag.generate import numbers_supported
from app.rag.index import get_active_index, parents_by_id
from app.rag.pipeline import ask
from app.rag.retrieve import retrieve_children
from app.schemas.response import ResponseType

METRIC_TARGETS = {
    "precision_at_5": 0.80,
    "scheme_accuracy_at_1": 0.95,
    "topic_accuracy_at_1": 0.90,
    "dup_rate": 0.0,
    "answer_support_rate": 0.95,
    "coverage_complete": True,
}

_FOOTER_RE = re.compile(r"Last updated from sources:\s*.+$", re.I | re.M)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_ADVICE_RE = re.compile(
    r"\b("
    r"should\s+you|recommend(?:ation)?|better\s+than|worse\s+than|"
    r"best\s+fund|invest\s+now|suitable\s+for\s+you|"
    r"i\s+suggest|you\s+should\s+buy"
    r")\b",
    re.I,
)


def sentence_count_body(text: str) -> int:
    body = _FOOTER_RE.sub("", text or "").strip()
    return len([s for s in _SENTENCE_SPLIT.split(body) if s.strip()])


def contains_advice(text: str) -> bool:
    return bool(_ADVICE_RE.search(text or ""))


def audit_index_quality(
    settings: Settings | None = None,
    index: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Coverage, dup rate, orphans, token band — against active index."""
    settings = settings or get_settings()
    store = index or get_active_index(settings)
    children = store["children"]
    parents = store["parents"]
    scheme_ids = sorted({c["scheme_id"] for c in children})
    report = validate_chunks(children, parents, scheme_ids)

    chunk_ids = [c["chunk_id"] for c in children]
    dup_rate = 1.0 - (len(set(chunk_ids)) / len(chunk_ids)) if chunk_ids else 0.0

    # Authoritative (scheme, topic) uniqueness among factual children
    pairs: dict[tuple[str, str], int] = defaultdict(int)
    for c in children:
        if c.get("is_performance_only"):
            continue
        pairs[(c["scheme_id"], c["topic"])] += 1
    multi = {k: v for k, v in pairs.items() if v > 1}

    required = (*REQUIRED_TOPICS, "statements_process")
    by_scheme: dict[str, set[str]] = defaultdict(set)
    for c in children:
        if not c.get("is_performance_only"):
            by_scheme[c["scheme_id"]].add(c["topic"])
    coverage_ok = all(
        all(t in by_scheme.get(sid, set()) for t in REQUIRED_TOPICS) for sid in scheme_ids
    )

    return {
        "ok": report["ok"] and dup_rate == 0.0 and not multi and coverage_ok,
        "dup_rate": round(dup_rate, 4),
        "multi_scheme_topic": {f"{a}|{b}": n for (a, b), n in multi.items()},
        "coverage_complete": coverage_ok,
        "coverage": report["coverage"],
        "stats": report["stats"],
        "errors": report["errors"],
        "warnings": report["warnings"],
        "required_topics": list(required),
        "scheme_ids": scheme_ids,
    }


def _hit_relevant(hit: dict[str, Any], expected_scheme: str, expected_topic: str) -> bool:
    return hit.get("scheme_id") == expected_scheme and hit.get("topic") == expected_topic


def evaluate_retrieval_golden(
    cases: list[dict[str, Any]],
    *,
    settings: Settings | None = None,
    index: dict[str, Any] | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """
    Precision@5, scheme accuracy@1, topic accuracy@1 on labeled golden queries.
    A hit is relevant when scheme_id and topic both match the label.
    """
    settings = settings or get_settings()
    store = index or get_active_index(settings)

    precisions: list[float] = []
    scheme_hits = 0
    topic_hits = 0
    per_case: list[dict[str, Any]] = []

    for case in cases:
        query = case["query"]
        scheme_id = case["scheme_id"]
        topic = case["topic"]
        signals = detect_query_signals(query)
        hits = retrieve_children(
            query,
            signals,
            children=store["children"],
            bm25=store["bm25"],
            dense=store["dense"],
            meta=store["meta"],
            settings=settings,
            top_k=top_k,
        )
        k = min(top_k, len(hits)) if hits else 0
        if k == 0:
            precisions.append(0.0)
            per_case.append(
                {
                    "query": query,
                    "precision_at_5": 0.0,
                    "scheme_at_1": False,
                    "topic_at_1": False,
                    "top": None,
                }
            )
            continue

        relevant = sum(1 for h in hits[:k] if _hit_relevant(h, scheme_id, topic))
        p = relevant / k
        precisions.append(p)

        top = hits[0]
        s_ok = top.get("scheme_id") == scheme_id
        t_ok = top.get("topic") == topic
        if s_ok:
            scheme_hits += 1
        if t_ok:
            topic_hits += 1

        per_case.append(
            {
                "query": query,
                "precision_at_5": round(p, 3),
                "scheme_at_1": s_ok,
                "topic_at_1": t_ok,
                "top": {
                    "scheme_id": top.get("scheme_id"),
                    "topic": top.get("topic"),
                    "chunk_id": top.get("chunk_id"),
                },
            }
        )

    n = len(cases) or 1
    return {
        "n": len(cases),
        "precision_at_5": round(sum(precisions) / n, 4),
        "scheme_accuracy_at_1": round(scheme_hits / n, 4),
        "topic_accuracy_at_1": round(topic_hits / n, 4),
        "cases": per_case,
        "meets_targets": (
            (sum(precisions) / n) >= METRIC_TARGETS["precision_at_5"]
            and (scheme_hits / n) >= METRIC_TARGETS["scheme_accuracy_at_1"]
            and (topic_hits / n) >= METRIC_TARGETS["topic_accuracy_at_1"]
        ),
    }


def evaluate_answer_support(
    cases: list[dict[str, Any]],
    *,
    settings: Settings | None = None,
    index: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fraction of ANSWER payloads whose numbers are supported by retrieved context."""
    settings = settings or get_settings()
    store = index or get_active_index(settings)
    supported = 0
    total = 0
    failures: list[str] = []

    for case in cases:
        total += 1
        payload = ask(case["query"], settings=settings, index=store)
        if payload.type != ResponseType.ANSWER:
            failures.append(f"not_answer:{case['query']}")
            continue

        signals = detect_query_signals(case["query"])
        hits = retrieve_children(
            case["query"],
            signals,
            children=store["children"],
            bm25=store["bm25"],
            dense=store["dense"],
            meta=store["meta"],
            settings=settings,
        )
        if not hits:
            failures.append(f"no_hits:{case['query']}")
            continue

        child = hits[0]
        parent_map = parents_by_id(store["parents"])
        parent = parent_map.get(child.get("parent_id") or "") or {}
        body = _FOOTER_RE.sub("", payload.text).strip()
        ok = numbers_supported(
            body,
            child.get("text") or "",
            parent.get("text") or "",
        )
        if ok:
            supported += 1
        else:
            failures.append(case["query"])

    rate = (supported / total) if total else 0.0
    return {
        "n": total,
        "supported": supported,
        "answer_support_rate": round(rate, 4),
        "failures": failures,
        "meets_target": rate >= METRIC_TARGETS["answer_support_rate"],
    }
