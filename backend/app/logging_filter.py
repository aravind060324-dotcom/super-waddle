"""Central log filter — never emit raw PII in log messages or args."""

from __future__ import annotations

import logging
from typing import Any

from app.guards.pii import redact_for_log


def _redact_obj(value: Any) -> Any:
    if isinstance(value, str):
        return redact_for_log(value)
    if isinstance(value, (list, tuple)):
        return type(value)(_redact_obj(v) for v in value)
    if isinstance(value, dict):
        return {k: _redact_obj(v) for k, v in value.items()}
    return value


class PiiRedactingFilter(logging.Filter):
    """Scrub PII patterns from LogRecord msg / args before emit."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = redact_for_log(record.msg)
            if record.args:
                if isinstance(record.args, dict):
                    record.args = _redact_obj(record.args)
                elif isinstance(record.args, tuple):
                    record.args = tuple(_redact_obj(a) for a in record.args)
                else:
                    record.args = _redact_obj(record.args)
        except Exception:
            # Never break logging; prefer dropping suspicious args
            record.args = ()
        return True


def install_pii_log_filter(logger_name: str = "mf_faq") -> None:
    """Attach redacting filter to the app logger tree (idempotent)."""
    log = logging.getLogger(logger_name)
    for existing in log.filters:
        if isinstance(existing, PiiRedactingFilter):
            return
    log.addFilter(PiiRedactingFilter())
    # Also cover root handlers that may log our records
    root = logging.getLogger()
    for existing in root.filters:
        if isinstance(existing, PiiRedactingFilter):
            return
    root.addFilter(PiiRedactingFilter())
