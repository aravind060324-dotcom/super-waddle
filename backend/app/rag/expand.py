"""Parent expand (small-to-big) after child retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def rough_token_count(text: str) -> int:
    return max(1, len((text or "").split()))


@dataclass
class ExpandedContext:
    winning_child: dict[str, Any]
    children_used: list[dict[str, Any]]
    parents: list[dict[str, Any]]
    context_text: str
    token_estimate: int


def expand_parents(
    hits: list[dict[str, Any]],
    parents: list[dict[str, Any]] | dict[str, dict[str, Any]],
    *,
    max_tokens: int = 1500,
) -> ExpandedContext | None:
    if not hits:
        return None

    by_id: dict[str, dict[str, Any]]
    if isinstance(parents, list):
        by_id = {p["parent_id"]: p for p in parents}
    else:
        by_id = parents

    seen_parents: set[str] = set()
    children_used: list[dict[str, Any]] = []
    parent_docs: list[dict[str, Any]] = []
    parts: list[str] = []
    tokens = 0

    for child in hits:
        pid = child.get("parent_id")
        if not pid or pid in seen_parents:
            continue
        parent = by_id.get(pid)
        if not parent:
            continue
        ptext = parent.get("text") or ""
        add = rough_token_count(ptext)
        if tokens + add > max_tokens and parent_docs:
            break
        seen_parents.add(pid)
        children_used.append(child)
        parent_docs.append(parent)
        parts.append(ptext)
        tokens += add

    if not children_used:
        # Fallback: use child text alone if parent missing
        child = hits[0]
        text = child.get("text") or ""
        return ExpandedContext(
            winning_child=child,
            children_used=[child],
            parents=[],
            context_text=text,
            token_estimate=rough_token_count(text),
        )

    return ExpandedContext(
        winning_child=children_used[0],
        children_used=children_used,
        parents=parent_docs,
        context_text="\n\n".join(parts),
        token_estimate=tokens,
    )
