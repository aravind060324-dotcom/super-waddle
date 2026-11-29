"""Unified ask(): Phase 2 gate → detect → hybrid RAG → format."""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings, get_settings
from app.guards.intent import Intent
from app.guards.pipeline import gate_message
from app.guards.refusal import out_of_scope_refusal
from app.rag.detect import detect_query_signals
from app.rag.expand import expand_parents
from app.rag.format import assert_answer_shape, format_answer
from app.rag.generate import generate_answer
from app.rag.index import get_active_index
from app.rag.retrieve import retrieve_children
from app.schemas.response import ResponsePayload

logger = logging.getLogger("mf_faq.rag")


def ask(
    query: str,
    *,
    thread_id: str = "ask",
    settings: Settings | None = None,
    index: dict[str, Any] | None = None,
) -> ResponsePayload:
    """
    Full Phase 3 entrypoint.
    Order: PII → Intent → (Refuse | Performance | RAG) → Format.
    """
    settings = settings or get_settings()
    gated = gate_message(query, thread_id=thread_id)
    if gated.blocked:
        assert gated.response is not None
        return gated.response
    if gated.intent != Intent.FACTUAL:
        return out_of_scope_refusal(thread_id=thread_id)

    try:
        store = index or get_active_index(settings)
    except FileNotFoundError:
        logger.warning("active_index_missing")
        return out_of_scope_refusal(
            thread_id=thread_id,
            reason="The knowledge index is not available yet.",
        )

    signals = detect_query_signals(query)
    hits = retrieve_children(
        query,
        signals,
        children=store["children"],
        bm25=store["bm25"],
        dense=store["dense"],
        meta=store["meta"],
        settings=settings,
    )

    if not hits:
        logger.info(
            "retrieval_miss scheme=%s topic=%s",
            signals.scheme_id,
            signals.topic,
        )
        return out_of_scope_refusal(thread_id=thread_id)

    ctx = expand_parents(
        hits,
        store["parents"],
        max_tokens=1500,
    )
    if ctx is None:
        return out_of_scope_refusal(thread_id=thread_id)

    draft = generate_answer(query, ctx, settings=settings)
    payload = format_answer(
        draft,
        ctx.winning_child,
        thread_id=thread_id,
        candidates=hits,
    )
    assert_answer_shape(payload)
    return payload
