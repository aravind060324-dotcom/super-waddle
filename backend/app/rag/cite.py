"""Citation selection from winning child only."""

from __future__ import annotations

from typing import Any

from app.schemas.response import Citation

_TRUST_RANK = {
    "sebi": 0,
    "amfi": 1,
    "amc": 2,
    "seed_groww": 3,
    "seed": 4,
}


def trust_rank(value: str | None) -> int:
    if not value:
        return 99
    return _TRUST_RANK.get(value.lower(), 50)


def select_citation(
    winning_child: dict[str, Any],
    candidates: list[dict[str, Any]] | None = None,
) -> Citation:
    """
    Exactly one citation from child source_url.
    If multiple same-score candidates provided, prefer higher source_trust.
    """
    chosen = winning_child
    if candidates:
        # Prefer same scheme/topic as winner, then better trust
        same = [
            c
            for c in candidates
            if c.get("scheme_id") == winning_child.get("scheme_id")
            and c.get("topic") == winning_child.get("topic")
        ] or list(candidates)
        same.sort(key=lambda c: (trust_rank(c.get("source_trust")), -float(c.get("score") or 0)))
        if same:
            chosen = same[0]

    url = chosen.get("source_url")
    if not url:
        raise ValueError("winning child missing source_url")
    label = chosen.get("citation_label") or f"{chosen.get('topic', 'fact')} — official source"
    scheme = chosen.get("scheme_id", "").replace("_", " ")
    if scheme:
        label = f"{scheme} / {chosen.get('topic', 'fact')}"
    return Citation(url=url, label=label)
