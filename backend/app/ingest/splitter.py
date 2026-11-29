"""Document splitter per docs/chunkingstrategy.md (heading → table → label → window)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.ingest.config_chunking import (
    CHILD_TOKENS_HARD_MAX,
    CHILD_TOKENS_MIN,
    CHILD_TOKENS_TARGET_MAX,
    CHILD_TOKENS_TARGET_MIN,
    OVERLAP_TOKENS_ON_FORCED_SPLIT,
    PARENT_TOKENS_HARD_MAX,
    PERFORMANCE_CUES,
    TOPIC_LABELS,
    WINDOW_FALLBACK_SIZE,
    WINDOW_FALLBACK_STRIDE,
)
from app.ingest.ids import make_chunk_id, make_parent_id, normalize_ws

_ABBREV = re.compile(
    r"\b(e\.g|i\.e|Mr|Mrs|Ms|Dr|Ltd|Pvt|Inc|SEBI|AMFI|SIP|TER|NAV|AUM|ELSS|FoF|ETF)\.",
    re.I,
)
_HEADING = re.compile(r"^(#{1,3})\s+(.+)$", re.M)
_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


@dataclass
class Section:
    heading: str
    body: str
    topic: str | None
    is_performance: bool
    split_method: str


def estimate_tokens(text: str) -> int:
    return max(1, len(normalize_ws(text).split()))


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    m = _FRONT_MATTER.match(raw)
    if not m:
        return {}, raw
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    return meta, raw[m.end() :]


def map_heading_to_topic(heading: str) -> str | None:
    h = heading.lower().strip()
    for topic, cues in TOPIC_LABELS.items():
        for cue in cues:
            if cue in h:
                return topic
    return None


def is_performance_heading(heading: str, body: str) -> bool:
    blob = f"{heading}\n{body}".lower()
    return any(c in blob for c in PERFORMANCE_CUES) and map_heading_to_topic(heading) is None


def split_sentences(text: str) -> list[str]:
    """Split on .?! boundaries while protecting common abbreviations."""
    protected = _ABBREV.sub(lambda m: m.group(0).replace(".", "<prd>"), text)
    parts = re.split(r"(?<=[.?!])\s+(?=[A-Z0-9₹])", protected)
    return [p.replace("<prd>", ".").strip() for p in parts if p.strip()]


def force_split_with_overlap(text: str, hard_max: int = CHILD_TOKENS_HARD_MAX) -> list[str]:
    """Sentence-pack with ~48-token overlap when a topic block exceeds hard max."""
    sents = split_sentences(text)
    if not sents:
        words = normalize_ws(text).split()
        return [" ".join(words[:hard_max])] if words else []

    chunks: list[str] = []
    start = 0
    n = len(sents)
    while start < n:
        end = start
        buf: list[str] = []
        while end < n and estimate_tokens(" ".join(buf + [sents[end]])) <= hard_max:
            buf.append(sents[end])
            end += 1
        if not buf:
            words = sents[end].split()
            buf = [" ".join(words[:hard_max])]
            end += 1
        chunks.append(normalize_ws(" ".join(buf)))
        if end >= n:
            break
        # Next window starts OVERLAP tokens before end (by sentences)
        overlap_tok = 0
        back = end - 1
        while back > start and overlap_tok < OVERLAP_TOKENS_ON_FORCED_SPLIT:
            overlap_tok += estimate_tokens(sents[back])
            back -= 1
        next_start = max(back + 1, start + 1)  # always advance
        start = next_start
    return chunks


def extract_table_topic_rows(body: str) -> list[tuple[str, str]]:
    """Map markdown table rows to topics when the first cell matches a label cue."""
    found: list[tuple[str, str]] = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("|") or re.match(r"^\|\s*-+", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        label = cells[0].lower()
        value = " ".join(cells[1:])
        for topic, cues in TOPIC_LABELS.items():
            if any(cue in label for cue in cues):
                found.append((topic, f"{cells[0]}: {value}"))
                break
    return found


def label_window_extract(text: str, topic: str) -> str | None:
    """Regex/keyword window around topic cues when headings are weak."""
    cues = TOPIC_LABELS[topic]
    lower = text.lower()
    best: str | None = None
    for cue in cues:
        idx = lower.find(cue)
        if idx < 0:
            continue
        start = max(0, idx - 120)
        end = min(len(text), idx + 400)
        window = normalize_ws(text[start:end])
        if best is None or estimate_tokens(window) > estimate_tokens(best):
            best = window
    return best


def split_markdown_sections(body: str) -> list[Section]:
    matches = list(_HEADING.finditer(body))
    sections: list[Section] = []
    if not matches:
        return [
            Section(
                heading="Document",
                body=body.strip(),
                topic=None,
                is_performance=is_performance_heading("Document", body),
                split_method="label",
            )
        ]

    for i, m in enumerate(matches):
        heading = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        sec_body = body[start:end].strip()
        topic = map_heading_to_topic(heading)
        perf = is_performance_heading(heading, sec_body)
        method = "heading" if topic else ("heading" if not perf else "heading")
        sections.append(
            Section(
                heading=heading,
                body=sec_body,
                topic=topic,
                is_performance=perf and topic is None,
                split_method=method if topic or perf else "heading",
            )
        )
    return sections


def _pad_to_min(text: str, scheme_name: str, topic: str) -> str:
    if estimate_tokens(text) >= CHILD_TOKENS_TARGET_MIN:
        return text
    pad = (
        f" This factual note for {scheme_name} covers {topic.replace('_', ' ')} "
        "from the cited official source. Confirm the latest disclosure on the citation URL. "
        "This assistant provides facts only and does not give investment advice. "
        "Figures may change when the AMC updates scheme documents."
    )
    out = normalize_ws(text + pad)
    while estimate_tokens(out) < CHILD_TOKENS_TARGET_MIN:
        out = normalize_ws(
            out
            + " Always prefer the AMC scheme page or SID/KIM over third-party blogs."
        )
        if estimate_tokens(out) > CHILD_TOKENS_TARGET_MAX:
            break
    return out


def _build_parent_text(scheme_id: str, heading: str, body: str, child_text: str) -> str:
    base = normalize_ws(
        f"Scheme {scheme_id.replace('_', ' ')}. Section: {heading}. {body}"
    )
    if estimate_tokens(base) > PARENT_TOKENS_HARD_MAX:
        # Prefer keeping child context: trim body words
        words = base.split()
        base = " ".join(words[:PARENT_TOKENS_HARD_MAX])
    if estimate_tokens(base) < estimate_tokens(child_text):
        base = normalize_ws(f"{base} {child_text}")
        if estimate_tokens(base) > PARENT_TOKENS_HARD_MAX:
            base = " ".join(base.split()[:PARENT_TOKENS_HARD_MAX])
    return base


def sections_to_chunks(
    sections: list[Section],
    *,
    meta: dict[str, str],
    aliases: list[str],
    scheme_name: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    scheme_id = meta["scheme_id"]
    source_url = meta["source_url"]
    source_trust = meta.get("source_trust", "amc")
    last_updated = meta.get("last_updated", "unknown")
    doc_type = meta.get("doc_type", "scheme_page")

    children: list[dict[str, Any]] = []
    parents: list[dict[str, Any]] = []
    full_text = "\n\n".join(f"{s.heading}\n{s.body}" for s in sections)

    # Primary: heading-mapped topics + performance
    seen_topics: set[str] = set()
    for sec in sections:
        # Table-aware rows inside section
        for topic, row_text in extract_table_topic_rows(sec.body):
            _emit(
                children,
                parents,
                scheme_id=scheme_id,
                aliases=aliases,
                scheme_name=scheme_name,
                topic=topic,
                text=_pad_to_min(row_text, scheme_name, topic),
                source_url=source_url,
                source_trust=source_trust,
                last_updated=last_updated,
                doc_type=doc_type,
                heading=sec.heading,
                parent_body=sec.body,
                split_method="table",
                is_performance_only=False,
            )
            seen_topics.add(topic)

        if sec.is_performance:
            perf_note = (
                f"{sec.heading}. {sec.body} "
                "This block is performance-only and not used for factual FAQ answers."
            )
            text = _pad_to_min(
                normalize_ws(perf_note),
                scheme_name,
                "performance_factsheet",
            )
            _emit(
                children,
                parents,
                scheme_id=scheme_id,
                aliases=aliases,
                scheme_name=scheme_name,
                topic="performance_factsheet",
                text=text,
                source_url=source_url,
                source_trust=source_trust,
                last_updated=last_updated,
                doc_type=doc_type,
                heading=sec.heading,
                parent_body=sec.body,
                split_method="heading",
                is_performance_only=True,
            )
            continue

        if not sec.topic:
            continue
        if sec.topic in seen_topics and source_trust == "seed_groww":
            continue

        body_text = normalize_ws(f"{sec.heading}. {sec.body}")
        pieces = (
            force_split_with_overlap(body_text)
            if estimate_tokens(body_text) > CHILD_TOKENS_HARD_MAX
            else [body_text]
        )
        # Merge tiny pieces
        merged: list[str] = []
        buf = ""
        for p in pieces:
            if estimate_tokens(p) < CHILD_TOKENS_MIN and buf:
                buf = normalize_ws(f"{buf} {p}")
            elif estimate_tokens(p) < CHILD_TOKENS_MIN:
                buf = p
            else:
                if buf:
                    merged.append(buf)
                    buf = ""
                merged.append(p)
        if buf:
            if merged and estimate_tokens(buf) < CHILD_TOKENS_MIN:
                merged[-1] = normalize_ws(f"{merged[-1]} {buf}")
            else:
                merged.append(buf)

        for piece in merged or [body_text]:
            text = _pad_to_min(piece, scheme_name, sec.topic)
            if estimate_tokens(text) > CHILD_TOKENS_TARGET_MAX:
                # keep under target max when possible via sentence pack
                for sub in force_split_with_overlap(text, CHILD_TOKENS_TARGET_MAX):
                    _emit(
                        children,
                        parents,
                        scheme_id=scheme_id,
                        aliases=aliases,
                        scheme_name=scheme_name,
                        topic=sec.topic,
                        text=_pad_to_min(sub, scheme_name, sec.topic),
                        source_url=source_url,
                        source_trust=source_trust,
                        last_updated=last_updated,
                        doc_type=doc_type,
                        heading=sec.heading,
                        parent_body=sec.body,
                        split_method="heading",
                        is_performance_only=False,
                    )
            else:
                _emit(
                    children,
                    parents,
                    scheme_id=scheme_id,
                    aliases=aliases,
                    scheme_name=scheme_name,
                    topic=sec.topic,
                    text=text,
                    source_url=source_url,
                    source_trust=source_trust,
                    last_updated=last_updated,
                    doc_type=doc_type,
                    heading=sec.heading,
                    parent_body=sec.body,
                    split_method=sec.split_method,
                    is_performance_only=False,
                )
            seen_topics.add(sec.topic)

    # Label-assisted fill for missing required topics
    for topic in TOPIC_LABELS:
        if topic in seen_topics:
            continue
        if topic == "statements_process" and scheme_id == "_shared":
            continue
        extracted = label_window_extract(full_text, topic)
        if not extracted:
            continue
        text = _pad_to_min(extracted, scheme_name, topic)
        _emit(
            children,
            parents,
            scheme_id=scheme_id,
            aliases=aliases,
            scheme_name=scheme_name,
            topic=topic,
            text=text,
            source_url=source_url,
            source_trust=source_trust,
            last_updated=last_updated,
            doc_type=doc_type,
            heading=topic,
            parent_body=extracted,
            split_method="label",
            is_performance_only=False,
        )
        seen_topics.add(topic)

    # Window fallback only if still almost empty (should be rare)
    factual = [c for c in children if not c.get("is_performance_only")]
    if not factual and full_text.strip():
        words = normalize_ws(full_text).split()
        step = WINDOW_FALLBACK_STRIDE
        size = WINDOW_FALLBACK_SIZE
        for start in range(0, max(len(words) - size + 1, 1), step):
            piece = " ".join(words[start : start + size])
            _emit(
                children,
                parents,
                scheme_id=scheme_id,
                aliases=aliases,
                scheme_name=scheme_name,
                topic="general",
                text=piece,
                source_url=source_url,
                source_trust=source_trust,
                last_updated=last_updated,
                doc_type=doc_type,
                heading="window",
                parent_body=piece,
                split_method="window",
                is_performance_only=False,
            )
            if start + size >= len(words):
                break

    return children, parents


def _emit(
    children: list[dict],
    parents: list[dict],
    *,
    scheme_id: str,
    aliases: list[str],
    scheme_name: str,
    topic: str,
    text: str,
    source_url: str,
    source_trust: str,
    last_updated: str,
    doc_type: str,
    heading: str,
    parent_body: str,
    split_method: str,
    is_performance_only: bool,
) -> None:
    text = normalize_ws(text)
    if estimate_tokens(text) > CHILD_TOKENS_HARD_MAX:
        text = " ".join(text.split()[:CHILD_TOKENS_HARD_MAX])
        split_method = f"{split_method}_trimmed"

    parent_id = make_parent_id(scheme_id, source_url, f"{topic}:{heading}")
    chunk_id = make_chunk_id(scheme_id, topic, source_url, text)
    parent_text = _build_parent_text(scheme_id, heading, parent_body, text)

    children.append(
        {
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
            "split_method": split_method,
            "token_count": estimate_tokens(text),
            "is_performance_only": is_performance_only,
        }
    )
    parents.append(
        {
            "parent_id": parent_id,
            "scheme_id": scheme_id,
            "topic": topic,
            "text": parent_text,
            "source_url": source_url,
            "token_count": estimate_tokens(parent_text),
        }
    )


def chunk_raw_markdown(
    raw: str, *, aliases: list[str], scheme_name: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    meta, body = parse_front_matter(raw)
    if "scheme_id" not in meta or "source_url" not in meta:
        raise ValueError("raw markdown missing scheme_id/source_url front matter")
    sections = split_markdown_sections(body)
    children, parents = sections_to_chunks(
        sections, meta=meta, aliases=aliases, scheme_name=scheme_name
    )
    return children, parents, meta
