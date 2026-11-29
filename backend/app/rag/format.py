"""Response formatter and post-checks."""

from __future__ import annotations

import re
from typing import Any

from app.config import get_settings
from app.rag.cite import select_citation
from app.rag.generate import _ADVICE_RE, cap_sentences, strip_advice
from app.schemas.response import DISCLAIMER_DEFAULT, ResponsePayload, ResponseType

_FOOTER_RE = re.compile(r"Last updated from sources:\s*.+$", re.I | re.M)


def append_footer(text: str, last_updated: str | None) -> str:
    date = last_updated or "unknown"
    footer = f"Last updated from sources: {date}"
    body = _FOOTER_RE.sub("", text).rstrip()
    return f"{body}\n\n{footer}"


def format_answer(
    draft: str,
    winning_child: dict[str, Any],
    *,
    thread_id: str = "ask",
    candidates: list[dict[str, Any]] | None = None,
) -> ResponsePayload:
    settings = get_settings()
    text = strip_advice(cap_sentences(draft, 3))
    if _ADVICE_RE.search(text):
        text = strip_advice(text)
    text = append_footer(text, winning_child.get("last_updated"))
    citation = select_citation(winning_child, candidates)

    return ResponsePayload(
        thread_id=thread_id,
        type=ResponseType.ANSWER,
        text=text,
        citation=citation,
        last_updated=winning_child.get("last_updated"),
        disclaimer=settings.disclaimer or DISCLAIMER_DEFAULT,
    )


def assert_answer_shape(payload: ResponsePayload) -> None:
    if payload.type != ResponseType.ANSWER:
        raise ValueError("expected answer type")
    if payload.citation is None or not payload.citation.url:
        raise ValueError("answer requires exactly one citation")
    if "Last updated from sources:" not in payload.text:
        raise ValueError("missing last_updated footer")
    # Body before footer ≤ 3 sentences
    body = _FOOTER_RE.sub("", payload.text).strip()
    sents = [s for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    if len(sents) > 3:
        raise ValueError(f"too many sentences: {len(sents)}")
