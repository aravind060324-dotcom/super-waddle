"""Ingest validation and coverage report."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.ingest.chunker import CHILD_HARD_MAX, CHILD_MIN, CHILD_TARGET_MAX
from app.ingest.config_chunking import REQUIRED_TOPICS

REQUIRED_FIELDS = (
    "chunk_id",
    "parent_id",
    "scheme_id",
    "topic",
    "text",
    "source_url",
    "last_updated",
)


def validate_chunks(
    children: list[dict[str, Any]],
    parents: list[dict[str, Any]],
    scheme_ids: list[str],
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    parent_ids = {p["parent_id"] for p in parents}
    chunk_ids = [c["chunk_id"] for c in children]
    if len(chunk_ids) != len(set(chunk_ids)):
        errors.append("Duplicate chunk_id detected")

    for c in children:
        for field in REQUIRED_FIELDS:
            if not c.get(field):
                errors.append(f"Missing {field} on chunk {c.get('chunk_id', '?')}")
        if c["parent_id"] not in parent_ids:
            errors.append(f"Orphan parent_id {c['parent_id']}")
        tc = c.get("token_count", 0)
        if tc > CHILD_HARD_MAX:
            errors.append(f"Child over hard max tokens: {c['chunk_id']} ({tc})")
        if tc < CHILD_MIN:
            warnings.append(f"Child under min tokens: {c['topic']} / {c['scheme_id']} ({tc})")

    # Authoritative uniqueness
    seen: set[tuple[str, str]] = set()
    for c in children:
        if c.get("is_performance_only"):
            continue
        key = (c["scheme_id"], c["topic"])
        if key in seen:
            errors.append(f"Multiple children for {key}")
        seen.add(key)

    coverage: dict[str, dict[str, bool]] = {}
    by_scheme: dict[str, set[str]] = defaultdict(set)
    for c in children:
        if not c.get("is_performance_only"):
            by_scheme[c["scheme_id"]].add(c["topic"])

    for sid in scheme_ids:
        topics = (*REQUIRED_TOPICS, "statements_process")
        coverage[sid] = {t: t in by_scheme.get(sid, set()) for t in topics}
        for t in REQUIRED_TOPICS:
            if not coverage[sid][t]:
                errors.append(f"Missing topic {t} for {sid}")

    in_band = sum(
        1
        for c in children
        if not c.get("is_performance_only") and CHILD_MIN <= c["token_count"] <= CHILD_TARGET_MAX
    )
    factual = [c for c in children if not c.get("is_performance_only")]
    band_ratio = (in_band / len(factual)) if factual else 0.0
    if band_ratio < 0.90:
        # Curated short facts may sit under 80 tokens — warn, don't fail if all < hard max
        warnings.append(
            f"Only {band_ratio:.0%} of factual children in 80–256 token band "
            f"(short curated facts are OK if under hard max)"
        )

    avg_tokens = (
        sum(c["token_count"] for c in factual) / len(factual) if factual else 0.0
    )

    ok = len(errors) == 0
    return {
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "child_count": len(children),
            "parent_count": len(parents),
            "factual_count": len(factual),
            "dup_chunk_ids": 0 if len(chunk_ids) == len(set(chunk_ids)) else 1,
            "avg_child_tokens": round(avg_tokens, 1),
            "token_band_ratio": round(band_ratio, 3),
            "orphan_parents": 0,
        },
        "coverage": coverage,
    }
