"""Chunking strategy splitter tests."""

from app.ingest.splitter import (
    force_split_with_overlap,
    map_heading_to_topic,
    parse_front_matter,
    split_markdown_sections,
)


def test_map_headings():
    assert map_heading_to_topic("Expense Ratio") == "expense_ratio"
    assert map_heading_to_topic("Exit Load") == "exit_load"
    assert map_heading_to_topic("Minimum SIP") == "min_sip"
    assert map_heading_to_topic("Benchmark") == "benchmark"


def test_parse_front_matter():
    raw = (
        "---\n"
        "scheme_id: hdfc_mid_cap_direct_growth\n"
        "source_url: https://example.com\n"
        "---\n\n# Title\n"
    )
    meta, body = parse_front_matter(raw)
    assert meta["scheme_id"] == "hdfc_mid_cap_direct_growth"
    assert body.lstrip().startswith("# Title")


def test_heading_sections():
    body = "# Fund\n\n## Expense Ratio\nTER 0.73\n\n## Exit Load\n1% within 1 year\n"
    sections = split_markdown_sections(body)
    topics = {s.topic for s in sections if s.topic}
    assert "expense_ratio" in topics
    assert "exit_load" in topics


def test_force_split_overlap_progresses():
    text = " ".join(f"Sentence number {i} about mutual fund exit load fees." for i in range(80))
    parts = force_split_with_overlap(text, hard_max=50)
    assert len(parts) >= 2
    assert all(len(p.split()) <= 55 for p in parts)
