"""Hybrid RRF smoke retrieval for Phase 1 exit criteria."""

from __future__ import annotations

from typing import Any

from app.ingest.bm25 import BM25Index
from app.ingest.embeddings import DenseVectorIndex


def rrf_fuse(
    dense_hits: list[tuple[str, float]],
    bm25_hits: list[tuple[str, float]],
    rrf_k: int = 60,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for rank, (doc_id, _) in enumerate(dense_hits):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank + 1)
    for rank, (doc_id, _) in enumerate(bm25_hits):
        scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank + 1)
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return ranked[:top_k]


def _dense_hits(
    dense: Any,
    query: str,
    *,
    query_vector: list[float] | None = None,
    top_k: int = 50,
) -> list[tuple[str, float]]:
    if isinstance(dense, DenseVectorIndex):
        if query_vector is None:
            raise ValueError("DenseVectorIndex requires query_vector")
        return dense.query(query_vector, top_k=top_k)
    # TfidfIndex
    return dense.query(query, top_k=top_k)


def hybrid_search(
    query: str,
    children: list[dict[str, Any]],
    bm25: BM25Index,
    dense: Any,
    *,
    scheme_id: str | None = None,
    topic: str | None = None,
    top_k: int = 5,
    rrf_k: int = 60,
    query_vector: list[float] | None = None,
) -> list[dict[str, Any]]:
    by_id = {c["chunk_id"]: c for c in children}
    allowed = {
        c["chunk_id"]
        for c in children
        if not c.get("is_performance_only")
        and (scheme_id is None or c["scheme_id"] == scheme_id)
        and (topic is None or c["topic"] == topic)
    }

    dense_hits = [
        (i, s)
        for i, s in _dense_hits(dense, query, query_vector=query_vector, top_k=50)
        if i in allowed
    ]
    bm25_hits = [(i, s) for i, s in bm25.score(query) if i in allowed and s > 0][:50]
    fused = rrf_fuse(dense_hits, bm25_hits, rrf_k=rrf_k, top_k=top_k)
    return [{**by_id[i], "score": score} for i, score in fused if i in by_id]


SMOKE_CASES = [
    ("expense ratio HDFC Large Cap", "hdfc_large_cap_direct_growth", "expense_ratio"),
    ("exit load HDFC Large Cap", "hdfc_large_cap_direct_growth", "exit_load"),
    ("expense ratio HDFC Mid Cap", "hdfc_mid_cap_direct_growth", "expense_ratio"),
    ("exit load HDFC Mid Cap", "hdfc_mid_cap_direct_growth", "exit_load"),
    ("expense ratio HDFC Small Cap", "hdfc_small_cap_direct_growth", "expense_ratio"),
    ("exit load HDFC Small Cap", "hdfc_small_cap_direct_growth", "exit_load"),
    ("expense ratio HDFC Multi Cap", "hdfc_multi_cap_direct_growth", "expense_ratio"),
    ("exit load HDFC Multi Cap", "hdfc_multi_cap_direct_growth", "exit_load"),
    ("expense ratio HDFC Silver ETF", "hdfc_silver_etf_fof_direct_growth", "expense_ratio"),
    ("exit load HDFC Silver ETF FoF", "hdfc_silver_etf_fof_direct_growth", "exit_load"),
    (
        "expense ratio Bajaj Finserv Flexi Cap",
        "bajaj_finserv_flexi_cap_fund_direct_growth",
        "expense_ratio",
    ),
    (
        "exit load Navi Nifty 50 Index",
        "navi_nifty_50_index_fund_direct_growth",
        "exit_load",
    ),
    (
        "expense ratio DSP Midcap",
        "dsp_blackrock_small_and_midcap_fund_direct_growth",
        "expense_ratio",
    ),
    ("exit load UTI Flexi Cap", "uti_equity_fund_direct_growth", "exit_load"),
    (
        "expense ratio Canara Robeco Large Cap",
        "canara_robeco_large_cap_fund_direct_growth",
        "expense_ratio",
    ),
    (
        "exit load WhiteOak Capital Mid Cap",
        "whiteoak_capital_mid_cap_fund_direct_growth",
        "exit_load",
    ),
    (
        "expense ratio ITI Small Cap",
        "iti_small_cap_fund_direct_growth",
        "expense_ratio",
    ),
    (
        "expense ratio Carnelian Small Cap",
        "carnelian_small_cap_fund_direct_growth",
        "expense_ratio",
    ),
    (
        "exit load Choice Large Mid Cap",
        "choice_large_mid_cap_fund_direct_growth",
        "exit_load",
    ),
    (
        "expense ratio Aditya Birla Sun Life Flexi Cap",
        "birla_sun_life_equity_fund_direct_growth",
        "expense_ratio",
    ),
]


def smoke_expense_ratio_large_cap(
    children: list[dict],
    bm25: BM25Index,
    dense: Any,
    *,
    settings: Any | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Runs full 10-query smoke set from chunkingstrategy §11."""
    results = []
    use_dense_vectors = isinstance(dense, DenseVectorIndex)
    for query, scheme_id, topic in SMOKE_CASES:
        qvec = None
        if use_dense_vectors:
            from app.ingest.embeddings import embed_query

            if settings is None or meta is None:
                raise ValueError("Dense vector smoke requires settings and meta")
            qvec = embed_query(query, settings, meta)
        hits = hybrid_search(
            query,
            children,
            bm25,
            dense,
            scheme_id=scheme_id,
            topic=topic,
            top_k=3,
            query_vector=qvec,
        )
        ok = bool(hits) and hits[0]["scheme_id"] == scheme_id and hits[0]["topic"] == topic
        results.append(
            {
                "query": query,
                "ok": ok,
                "top": [
                    {
                        "scheme_id": h["scheme_id"],
                        "topic": h["topic"],
                        "score": h["score"],
                        "source_url": h["source_url"],
                    }
                    for h in hits[:1]
                ],
            }
        )
    return {
        "ok": all(r["ok"] for r in results),
        "passed": sum(1 for r in results if r["ok"]),
        "total": len(results),
        "cases": results,
    }
