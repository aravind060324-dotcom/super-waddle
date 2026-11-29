"""Phase 2 gate: PII → Intent → Refuse | Performance | FACTUAL passthrough."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.guards.intent import Intent, classify_intent
from app.guards.pii import contains_pii, redact_for_log
from app.guards.refusal import (
    advisory_refusal,
    out_of_scope_refusal,
    performance_link_response,
    privacy_refusal,
)
from app.schemas.response import ResponsePayload

logger = logging.getLogger("mf_faq.guards")


@dataclass
class GateResult:
    intent: Intent | None
    blocked: bool
    """True when a final ResponsePayload is ready (no RAG)."""
    response: ResponsePayload | None
    safe_log_text: str


def gate_message(text: str, thread_id: str = "gate") -> GateResult:
    """
    Run Phase 2 gates.
    - PII → privacy_refusal (intent None)
    - ADVISORY / OUT_OF_SCOPE / PERFORMANCE → response payload
    - FACTUAL → response None (Phase 3 RAG)
    """
    safe = redact_for_log(text or "")
    if contains_pii(text or ""):
        # Do not log raw message body
        logger.info("privacy_refusal triggered kinds_redacted=%s", safe)
        return GateResult(
            intent=None,
            blocked=True,
            response=privacy_refusal(thread_id=thread_id),
            safe_log_text=safe,
        )

    intent = classify_intent(text or "")
    logger.info("intent=%s text=%s", intent.value, safe[:200])

    if intent == Intent.ADVISORY:
        return GateResult(
            intent=intent,
            blocked=True,
            response=advisory_refusal(thread_id=thread_id),
            safe_log_text=safe,
        )
    if intent == Intent.PERFORMANCE:
        return GateResult(
            intent=intent,
            blocked=True,
            response=performance_link_response(text or "", thread_id=thread_id),
            safe_log_text=safe,
        )
    if intent == Intent.OUT_OF_SCOPE:
        return GateResult(
            intent=intent,
            blocked=True,
            response=out_of_scope_refusal(thread_id=thread_id),
            safe_log_text=safe,
        )

    # FACTUAL — ready for Phase 3
    return GateResult(
        intent=intent,
        blocked=False,
        response=None,
        safe_log_text=safe,
    )
