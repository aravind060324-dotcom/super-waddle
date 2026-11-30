"""Phase 3 — hybrid RAG ask() exit criteria."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.config import get_settings
from app.main import app
from app.rag.detect import detect_query_signals, detect_topic
from app.rag.index import get_active_index
from app.rag.pipeline import ask
from app.rag.retrieve import retrieve_children
from app.schemas.response import ResponseType
from fastapi.testclient import TestClient

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "phase3_golden.json").read_text(encoding="utf-8")
)

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_ADVICE = re.compile(
    r"\b(should\s+you|recommend|better\s+than|best\s+fund|invest\s+now)\b",
    re.I,
)


def _body_sentences(text: str) -> list[str]:
    body = re.sub(r"Last updated from sources:\s*.+$", "", text, flags=re.I | re.M).strip()
    return [s for s in _SENTENCE_SPLIT.split(body) if s.strip()]


def test_detect_topic_cues():
    assert detect_topic("What is the TER?") == "expense_ratio"
    assert detect_topic("exit load please") == "exit_load"
    assert detect_topic("minimum SIP amount") == "min_sip"


def test_golden_factual_answers():
    for case in FIXTURES["factual"]:
        payload = ask(case["query"])
        assert payload.type == ResponseType.ANSWER, case["query"]
        assert payload.citation is not None and payload.citation.url
        assert "Last updated from sources:" in payload.text
        assert len(_body_sentences(payload.text)) <= 3
        assert not _ADVICE.search(payload.text), payload.text

        signals = detect_query_signals(case["query"])
        store = get_active_index(get_settings())
        hits = retrieve_children(
            case["query"],
            signals,
            children=store["children"],
            bm25=store["bm25"],
            dense=store["dense"],
            meta=store["meta"],
        )
        assert hits, case["query"]
        assert hits[0]["scheme_id"] == case["scheme_id"], case
        assert hits[0]["topic"] == case["topic"], case
        assert not hits[0].get("is_performance_only")


def test_keyword_bm25_path_exit_load_and_ter():
    store = get_active_index(get_settings())
    for case in FIXTURES["factual"]:
        if not case.get("keyword"):
            continue
        signals = detect_query_signals(case["query"])
        hits = retrieve_children(
            case["query"],
            signals,
            children=store["children"],
            bm25=store["bm25"],
            dense=store["dense"],
            meta=store["meta"],
        )
        assert hits and hits[0]["topic"] == case["topic"]
        # BM25 alone should also surface the topic (not dense-only).
        # With full AMC catalogs, filter to the target scheme and use a wider top-k.
        by_id = {c["chunk_id"]: c for c in store["children"]}
        bm25_hits = []
        for i, s in store["bm25"].score(case["query"]):
            if s <= 0:
                continue
            child = by_id.get(i)
            if not child:
                continue
            if child.get("scheme_id") != case["scheme_id"]:
                continue
            bm25_hits.append((i, s))
            if len(bm25_hits) >= 20:
                break
        topics = {by_id[i]["topic"] for i, _ in bm25_hits}
        assert case["topic"] in topics, case


def test_oos_and_advisory_via_ask():
    for q in FIXTURES["oos"]:
        payload = ask(q)
        assert payload.type == ResponseType.REFUSAL
        assert payload.citation is not None
    for q in FIXTURES["advisory"]:
        payload = ask(q)
        assert payload.type == ResponseType.REFUSAL
        assert payload.citation is not None


def test_ask_endpoint():
    client = TestClient(app)
    res = client.post(
        "/ask",
        json={"text": "What is the expense ratio of HDFC Large Cap Fund Direct Growth?"},
    )
    assert res.status_code == 200
    body = res.json()["response"]
    assert body["type"] == "answer"
    assert body["citation"]["url"]
    assert "Last updated from sources:" in body["text"]
