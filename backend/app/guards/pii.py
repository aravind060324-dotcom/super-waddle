"""PII detection — never persist or echo raw PII."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PiiMatch:
    kind: str
    span: tuple[int, int]


# Order matters for overlapping patterns — more specific first
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "pan",
        re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", re.I),
    ),
    (
        "aadhaar",
        re.compile(r"\b(\d{4}[\s-]?\d{4}[\s-]?\d{4})\b"),
    ),
    (
        "email",
        re.compile(r"\b([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})\b", re.I),
    ),
    (
        "phone",
        re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)"),
    ),
    (
        "otp",
        re.compile(r"\b(?:otp|one[\s-]?time[\s-]?password)\b[^\n\d]{0,20}\b(\d{4,8})\b", re.I),
    ),
    (
        "otp",
        re.compile(r"\b(\d{4,8})\b(?=[^\n]{0,20}\b(?:otp|one[\s-]?time)\b)", re.I),
    ),
    (
        "account",
        re.compile(
            r"\b(?:account|a/c|acct|folio)(?:\s*(?:no|number|#))?[\s:.-]*([0-9]{9,18})\b",
            re.I,
        ),
    ),
    (
        "account",
        re.compile(r"\b([0-9]{11,18})\b"),  # long bare digit runs (masked/partial still sensitive)
    ),
]


def detect_pii(text: str) -> list[PiiMatch]:
    if not text or not text.strip():
        return []
    matches: list[PiiMatch] = []
    seen: set[tuple[str, int, int]] = set()
    for kind, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            # Prefer capture group if present
            if m.lastindex:
                start, end = m.start(1), m.end(1)
            else:
                start, end = m.start(), m.end()
            key = (kind, start, end)
            if key in seen:
                continue
            seen.add(key)
            matches.append(PiiMatch(kind=kind, span=(start, end)))
    return matches


def contains_pii(text: str) -> bool:
    return bool(detect_pii(text))


def redact_for_log(text: str) -> str:
    """Replace detected PII spans with placeholders for safe logging."""
    matches = detect_pii(text)
    if not matches:
        return text
    # Replace from end so indices stay valid
    out = text
    for match in sorted(matches, key=lambda m: m.span[0], reverse=True):
        start, end = match.span
        out = out[:start] + f"[{match.kind.upper()}_REDACTED]" + out[end:]
    return out
