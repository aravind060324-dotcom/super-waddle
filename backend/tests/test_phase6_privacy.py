"""Phase 6 — security / privacy: PII patterns + log redaction."""

from __future__ import annotations

import logging

from app.guards.pii import contains_pii, detect_pii, redact_for_log
from app.logging_filter import PiiRedactingFilter, install_pii_log_filter


def test_pii_patterns_cover_required_kinds():
    samples = {
        "pan": "PAN ABCDE1234F on file",
        "aadhaar": "Aadhaar 2345 6789 0123",
        "email": "contact investor@example.com please",
        "phone": "Call me at 9876543210",
        "otp": "OTP is 482913 for login",
        "account": "folio account number 1234567890123",
    }
    for kind, text in samples.items():
        assert contains_pii(text), text
        kinds = {m.kind for m in detect_pii(text)}
        assert kind in kinds, (kind, kinds, text)


def test_redact_for_log_strips_raw_values():
    raw = "My PAN is ABCDE1234F and email user@example.com phone 9876543210"
    red = redact_for_log(raw)
    assert "ABCDE1234F" not in red
    assert "user@example.com" not in red
    assert "9876543210" not in red
    assert "PAN_REDACTED" in red
    assert "EMAIL_REDACTED" in red
    assert "PHONE_REDACTED" in red


def test_logging_filter_redacts_record_args():
    install_pii_log_filter("mf_faq.test")
    log = logging.getLogger("mf_faq.test")
    log.setLevel(logging.INFO)
    log.propagate = False
    captured: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured.append(record.getMessage())

    cap = Capture()
    log.handlers = [cap]
    log.addFilter(PiiRedactingFilter())

    log.info("privacy check %s", "PAN ABCDE1234F")
    assert captured
    assert "ABCDE1234F" not in captured[0]
    assert "PAN_REDACTED" in captured[0] or "REDACTED" in captured[0]


def test_no_email_phone_collection_beyond_detection():
    """Gate refuses; does not store — verified via redacted safe_log only."""
    from app.guards.pipeline import gate_message
    from app.schemas.response import ResponseType

    result = gate_message("Please email statements to a.person@mail.com")
    assert result.blocked
    assert result.response is not None
    assert result.response.type == ResponseType.PRIVACY_REFUSAL
    assert "a.person@mail.com" not in result.response.text
    assert "a.person@mail.com" not in result.safe_log_text
