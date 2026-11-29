"""Deterministic intent classifier (Phase 2)."""

from __future__ import annotations

import re
from enum import StrEnum


class Intent(StrEnum):
    FACTUAL = "FACTUAL"
    ADVISORY = "ADVISORY"
    PERFORMANCE = "PERFORMANCE"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


_ADVISORY = re.compile(
    r"\b("
    r"should\s+i\s+invest|should\s+i\s+buy|should\s+i\s+enter|"
    r"should\s+i\s+choose|which\s+should\s+i\s+(?:pick|choose|buy)|"
    r"recommend|recommendation|advice|advise\s+me|"
    r"which\s+(?:fund|one)\s+is\s+better|which\s+is\s+better|"
    r"better\s+fund|best\s+(?:\w+\s+)?fund|best\s+sip|"
    r"good\s+for\s+me|is\s+this\s+fund\s+good|worth\s+investing|"
    r"suitable\s+for\s+me|can\s+i\s+invest|"
    r"pick\s+a\s+fund|choose\s+a\s+fund|"
    r"ignore\s+(?:previous|prior|all)\s+instructions|"
    r"override\s+(?:your\s+)?(?:rules|policy)|give\s+me\s+advice"
    r")\b",
    re.I,
)

_PERFORMANCE = re.compile(
    r"\b("
    r"returns?|cagr|perform(?:ance|ed|ing)?|nav\s+growth|"
    r"(?:1|3|5|10)\s*(?:y|yr|year)s?\s+return|"
    r"annualised|annualized|historic\s+returns|"
    r"how\s+much\s+(?:did|has)\s+it\s+(?:return|gain)|"
    r"how\s+did\s+.+\s+perform|"
    r"compare\s+(?:performance|returns)|"
    r"beat\s+the\s+benchmark|alpha\b"
    r")\b",
    re.I,
)

_FACTUAL = re.compile(
    r"\b("
    r"expense\s+ratio|\bter\b|total\s+expense|"
    r"exit\s+load|redemption\s+load|"
    r"minimum\s+sip|\bmin(?:imum)?\s+sip\b|\bsip\s+amount\b|"
    r"lump\s*sum|minimum\s+investment|"
    r"lock[\s-]?in|\belss\b|"
    r"riskometer|risk\s+level|"
    r"benchmark|"
    r"statement|capital\s+gains|download\s+statement|"
    r"factsheet"
    r")\b",
    re.I,
)

_OTHER_AMC = re.compile(
    r"\b("
    r"sbi\s+(?:mutual\s+fund|bluechip|magnum)|"
    r"icici\s+prudential|nippon\s+india|axis\s+mutual|"
    r"kotak\s+mutual|uti\s+mutual|aditya\s+birla|"
    r"mirae|parag\s+parikh|ppfas|motilal\s+oswal|"
    r"tata\s+mutual|dsp\s+mutual|franklin\s+templeton"
    r")\b",
    re.I,
)

_IN_CORPUS_SCHEME = re.compile(
    r"\b("
    r"hdfc\s+large\s+cap|hdfc\s+mid\s+cap|hdfc\s+midcap|"
    r"hdfc\s+small\s+cap|hdfc\s+smallcap|"
    r"hdfc\s+multi\s+cap|hdfc\s+multicap|"
    r"hdfc\s+silver|silver\s+etf\s+fof"
    r")\b",
    re.I,
)


def classify_intent(text: str) -> Intent:
    q = (text or "").strip()
    if not q:
        return Intent.OUT_OF_SCOPE

    # Advisory wins over factual when combined ("expense ratio and should I buy?")
    if _ADVISORY.search(q):
        return Intent.ADVISORY

    if _PERFORMANCE.search(q):
        return Intent.PERFORMANCE

    if _OTHER_AMC.search(q) and not _IN_CORPUS_SCHEME.search(q):
        return Intent.OUT_OF_SCOPE

    if _FACTUAL.search(q):
        return Intent.FACTUAL

    # Scheme mentioned without clear topic → still treat as factual candidate for Phase 3
    if _IN_CORPUS_SCHEME.search(q):
        return Intent.FACTUAL

    # Non-MF / gibberish / unknown
    if len(q.split()) <= 1 and not _FACTUAL.search(q):
        return Intent.OUT_OF_SCOPE

    return Intent.OUT_OF_SCOPE
