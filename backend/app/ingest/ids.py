"""Stable chunk / parent ids."""

from __future__ import annotations

import hashlib
import re


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def text_fingerprint(text: str) -> str:
    norm = normalize_ws(text)
    head = norm[:200]
    return f"{head}|{len(norm)}"


def sha256_hex(*parts: str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def make_chunk_id(scheme_id: str, topic: str, source_url: str, text: str) -> str:
    return sha256_hex(scheme_id, topic, source_url, text_fingerprint(text))


def make_parent_id(scheme_id: str, source_url: str, section_anchor: str) -> str:
    return sha256_hex(scheme_id, source_url, section_anchor)
