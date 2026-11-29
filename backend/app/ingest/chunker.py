"""Orchestrate raw-doc splitting + cleaned JSON fallback per chunkingstrategy.md."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.ingest.config_chunking import TRUST_RANK
from app.ingest.ids import make_chunk_id, make_parent_id, normalize_ws
from app.ingest.splitter import chunk_raw_markdown, estimate_tokens

# Re-export for validators / tests
CHILD_MIN = 40
CHILD_TARGET_MAX = 256
CHILD_HARD_MAX = 320


def load_registry(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _aliases_for(scheme_id: str, registry: dict[str, Any]) -> list[str]:
    for s in registry.get("schemes", []):
        if s["scheme_id"] == scheme_id:
            return list(s.get("aliases", []))
    return []


def _name_for(scheme_id: str, registry: dict[str, Any]) -> str:
    for s in registry.get("schemes", []):
        if s["scheme_id"] == scheme_id:
            return s.get("name", scheme_id)
    return scheme_id.replace("_", " ")


def dedupe_authoritative(children: list[dict]) -> list[dict]:
    """Keep one child per (scheme_id, topic) by trust rank (AMC > seed)."""
    best: dict[tuple[str, str], dict] = {}
    for c in children:
        key = (c["scheme_id"], c["topic"])
        prev = best.get(key)
        if prev is None:
            best[key] = c
            continue
        prev_rank = TRUST_RANK.get(prev.get("source_trust", "seed_groww"), 99)
        new_rank = TRUST_RANK.get(c.get("source_trust", "seed_groww"), 99)
        if new_rank < prev_rank:
            best[key] = c
        elif new_rank == prev_rank and c.get("split_method") == "heading":
            # Prefer heading-split over label/window when trust ties
            if prev.get("split_method") != "heading":
                best[key] = c
    return list(best.values())


def _emit_from_cleaned_fact(
    *,
    scheme_id: str,
    aliases: list[str],
    topic: str,
    payload: dict[str, Any],
    last_updated: str,
    is_performance_only: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    text = normalize_ws(payload["text"])
    source_url = payload["source_url"]
    source_trust = payload.get("source_trust", "seed_groww")
    doc_type = payload.get("doc_type", "scheme_page")
    parent_id = make_parent_id(scheme_id, source_url, topic)
    chunk_id = make_chunk_id(scheme_id, topic, source_url, text)
    parent_text = normalize_ws(
        f"Scheme: {scheme_id.replace('_', ' ')}. Topic: {topic.replace('_', ' ')}. {text}"
    )
    child = {
        "chunk_id": chunk_id,
        "parent_id": parent_id,
        "scheme_id": scheme_id,
        "scheme_aliases": aliases,
        "topic": topic,
        "text": text,
        "source_url": source_url,
        "source_trust": source_trust,
        "last_updated": last_updated,
        "doc_type": doc_type,
        "split_method": "label",
        "token_count": estimate_tokens(text),
        "is_performance_only": is_performance_only,
    }
    parent = {
        "parent_id": parent_id,
        "scheme_id": scheme_id,
        "topic": topic,
        "text": parent_text,
        "source_url": source_url,
        "token_count": estimate_tokens(parent_text),
    }
    return child, parent


def chunk_cleaned_json(
    doc: dict[str, Any], registry: dict[str, Any]
) -> tuple[list[dict], list[dict]]:
    children: list[dict] = []
    parents: list[dict] = []
    scheme_id = doc["scheme_id"]
    if scheme_id == "_shared":
        payload = doc["facts"]["statements_process"]
        as_of = doc.get("facts_as_of") or "unknown"
        for sid in payload.get("applies_to_schemes", []):
            aliases = _aliases_for(sid, registry)
            child, parent = _emit_from_cleaned_fact(
                scheme_id=sid,
                aliases=aliases,
                topic="statements_process",
                payload=payload,
                last_updated=as_of,
            )
            children.append(child)
            parents.append(parent)
        return children, parents

    aliases = _aliases_for(scheme_id, registry)
    as_of = doc.get("facts_as_of") or registry.get("facts_as_of") or "unknown"
    for topic, payload in doc.get("facts", {}).items():
        child, parent = _emit_from_cleaned_fact(
            scheme_id=scheme_id,
            aliases=aliases,
            topic=topic,
            payload=payload,
            last_updated=as_of,
        )
        children.append(child)
        parents.append(parent)
    perf = doc.get("performance_note")
    if perf:
        child, parent = _emit_from_cleaned_fact(
            scheme_id=scheme_id,
            aliases=aliases,
            topic="performance_factsheet",
            payload={**perf, "source_trust": "amc", "doc_type": "scheme_page"},
            last_updated=as_of,
            is_performance_only=True,
        )
        children.append(child)
        parents.append(parent)
    return children, parents


def chunk_raw_file(path: Path, registry: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    from app.ingest.splitter import parse_front_matter, split_markdown_sections

    raw = path.read_text(encoding="utf-8")
    meta, body = parse_front_matter(raw)
    scheme_id = meta.get("scheme_id", "")
    if scheme_id == "_shared":
        applies = [
            s.strip()
            for s in meta.get("applies_to_schemes", "").split(",")
            if s.strip()
        ]
        sections = split_markdown_sections(body)
        body_text = normalize_ws(" ".join(f"{s.heading}. {s.body}" for s in sections))
        all_ch: list[dict] = []
        all_pa: list[dict] = []
        for sid in applies:
            aliases = _aliases_for(sid, registry)
            child, parent = _emit_from_cleaned_fact(
                scheme_id=sid,
                aliases=aliases,
                topic="statements_process",
                payload={
                    "text": body_text,
                    "source_url": meta["source_url"],
                    "source_trust": meta.get("source_trust", "amc"),
                    "doc_type": meta.get("doc_type", "amfi"),
                },
                last_updated=meta.get("last_updated", "unknown"),
            )
            child["split_method"] = "heading"
            all_ch.append(child)
            all_pa.append(parent)
        return all_ch, all_pa

    aliases = _aliases_for(scheme_id, registry)
    name = _name_for(scheme_id, registry)
    ch, pa, _ = chunk_raw_markdown(raw, aliases=aliases, scheme_name=name)
    return ch, pa


def build_chunks(
    raw_dir: Path, cleaned_dir: Path, registry_path: Path
) -> tuple[list[dict], list[dict]]:
    """Primary: raw markdown (heading/table/label). Fallback/supplement: cleaned JSON."""
    registry = load_registry(registry_path)
    all_children: list[dict] = []
    all_parents: list[dict] = []

    for path in sorted(raw_dir.glob("*.md")):
        if path.name.upper() == "README.MD" or path.name == "README.md":
            continue
        ch, pa = chunk_raw_file(path, registry)
        all_children.extend(ch)
        all_parents.extend(pa)

    for path in sorted(cleaned_dir.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        ch, pa = chunk_cleaned_json(doc, registry)
        all_children.extend(ch)
        all_parents.extend(pa)

    all_children = dedupe_authoritative(all_children)
    parent_map = {p["parent_id"]: p for p in all_parents}
    # Rebuild missing parents if orphaned after dedupe
    parents = []
    for c in all_children:
        if c["parent_id"] in parent_map:
            parents.append(parent_map[c["parent_id"]])
        else:
            parents.append(
                {
                    "parent_id": c["parent_id"],
                    "scheme_id": c["scheme_id"],
                    "topic": c["topic"],
                    "text": c["text"],
                    "source_url": c["source_url"],
                    "token_count": c["token_count"],
                }
            )
    # unique parents
    uniq = {p["parent_id"]: p for p in parents}
    return all_children, list(uniq.values())


def build_chunks_from_cleaned(
    cleaned_dir: Path, registry_path: Path
) -> tuple[list[dict], list[dict]]:
    """Backward-compatible entry: also reads sibling raw/ directory."""
    raw_dir = cleaned_dir.parent / "raw"
    return build_chunks(raw_dir, cleaned_dir, registry_path)
