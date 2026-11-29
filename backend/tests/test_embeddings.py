"""Embedding strategy unit tests."""

from app.config import Settings
from app.ingest.embeddings import embed_input_text, fingerprint, resolve_backend


def test_embed_input_prefix():
    child = {
        "topic": "expense_ratio",
        "scheme_id": "hdfc_large_cap_direct_growth",
        "scheme_aliases": ["hdfc large cap"],
        "text": "TER is 0.99%.",
    }
    s = embed_input_text(child)
    assert "topic=expense_ratio" in s
    assert "scheme=hdfc_large_cap_direct_growth" in s
    assert "0.99%" in s


def test_fingerprint_stable():
    assert fingerprint("abc") == fingerprint("abc")
    assert fingerprint("abc") != fingerprint("abcd")


def test_resolve_backend_auto_hashing_without_key():
    s = Settings(embedding_backend="auto", embedding_api_key="", llm_api_key="")
    # Without OpenAI key / sentence-transformers → hashing_local dense
    assert resolve_backend(s) in {"hashing_local", "local_minilm"}


def test_hashing_embed_deterministic():
    from app.ingest.embeddings import _hashing_embed

    a = _hashing_embed("topic=expense_ratio; scheme=hdfc_large_cap; TER 0.99%")
    b = _hashing_embed("topic=expense_ratio; scheme=hdfc_large_cap; TER 0.99%")
    assert a == b
    assert abs(sum(x * x for x in a) - 1.0) < 1e-6
