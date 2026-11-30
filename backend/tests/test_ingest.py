"""Phase 1 — chunk + ingest smoke."""

from pathlib import Path

from app.config import PROJECT_ROOT, get_settings
from app.ingest.chunker import build_chunks_from_cleaned
from app.ingest.pipeline import run_ingest
from app.ingest.validate import validate_chunks


def test_chunk_coverage():
    cleaned = PROJECT_ROOT / "data" / "corpus" / "cleaned"
    registry = PROJECT_ROOT / "data" / "registry" / "sources.json"
    children, parents = build_chunks_from_cleaned(cleaned, registry)
    scheme_ids = [
        "hdfc_large_cap_direct_growth",
        "hdfc_mid_cap_direct_growth",
        "hdfc_small_cap_direct_growth",
        "hdfc_multi_cap_direct_growth",
        "hdfc_silver_etf_fof_direct_growth",
    ]
    report = validate_chunks(children, parents, scheme_ids)
    assert report["ok"], report["errors"]
    assert report["stats"]["dup_chunk_ids"] == 0


def test_ingest_swaps_and_smoke(monkeypatch):
    # Avoid OpenAI rate limits / network during CI — hashing_local is deterministic.
    monkeypatch.setenv("EMBEDDING_BACKEND", "hashing_local")
    get_settings.cache_clear()
    try:
        result = run_ingest(PROJECT_ROOT)
        assert result["swapped"] is True, result
        assert result["report"]["smoke"]["ok"] is True
        active = Path(result["active"])
        assert (active / "children.json").exists()
        assert (active / "bm25.json").exists()
        assert (active / "dense_tfidf.json").exists()
        assert (active / "dense_vectors.json").exists()
        meta = (active / "meta.json").read_text(encoding="utf-8")
        assert "embedding_backend" in meta
    finally:
        get_settings.cache_clear()
