"""Query understanding: scheme_id + topic cues for retrieval filters."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.guards.refusal import detect_scheme_id

# Ordered: more specific / longer cues first where patterns overlap
_TOPIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "expense_ratio",
        re.compile(
            r"\b(expense\s+ratio|\bter\b|total\s+expense(?:\s+ratio)?)\b",
            re.I,
        ),
    ),
    (
        "exit_load",
        re.compile(r"\b(exit\s+load|redemption\s+load)\b", re.I),
    ),
    (
        "min_sip",
        re.compile(
            r"\b(min(?:imum)?\s+sip|sip\s+amount|sip\s+minimum|minimum\s+systematic)\b",
            re.I,
        ),
    ),
    (
        "min_lump_sum",
        re.compile(
            r"\b(lump[\s-]?sum|minimum\s+(?:lump|investment)|min(?:imum)?\s+investment)\b",
            re.I,
        ),
    ),
    (
        "elss_lock_in",
        re.compile(r"\b(lock[\s-]?in|\belss\b)\b", re.I),
    ),
    (
        "riskometer",
        re.compile(r"\b(riskometer|risk\s+(?:level|meter|o[\s-]?meter))\b", re.I),
    ),
    (
        "benchmark",
        re.compile(r"\b(benchmark(?:\s+index)?)\b", re.I),
    ),
    (
        "statements_process",
        re.compile(
            r"\b("
            r"statements?|capital\s+gains|"
            r"download\s+statements?|account\s+statements?"
            r")\b",
            re.I,
        ),
    ),
]


@dataclass(frozen=True)
class QuerySignals:
    scheme_id: str | None
    topic: str | None
    raw: str


def detect_topic(text: str) -> str | None:
    q = text or ""
    for topic, pattern in _TOPIC_PATTERNS:
        if pattern.search(q):
            return topic
    return None


def detect_query_signals(text: str) -> QuerySignals:
    return QuerySignals(
        scheme_id=detect_scheme_id(text or ""),
        topic=detect_topic(text or ""),
        raw=text or "",
    )
