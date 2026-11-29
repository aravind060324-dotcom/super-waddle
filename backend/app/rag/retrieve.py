"""Hybrid dense + BM25 retrieval with RRF and soft topic retry."""

from __future__ import annotations

from typing import Any

from app.config import Settings, get_settings
from app.ingest.bm25 import BM25Index
from app.ingest.embeddings import DenseVectorIndex, embed_query
from app.ingest.retrieve_smoke import hybrid_search, rrf_fuse
from app.rag.detect import QuerySignals


def _embed_for_index(
    query: str,
    dense: Any,
    meta: dict[str, Any],
    settings: Settings,
) -> list[float] | None:
    if isinstance(dense, DenseVectorIndex):
        return embed_query(query, settings, meta)
    return None


def retrieve_children(
    query: str,
    signals: QuerySignals,
    *,
    children: list[dict[str, Any]],
    bm25: BM25Index,
    dense: Any,
    meta: dict[str, Any],
    settings: Settings | None = None,
    top_k: int | None = None,
    rrf_k: int | None = None,
    soft_topic_retry: bool = True,
) -> list[dict[str, Any]]:
    """
    Filtered hybrid search.
    Soft topic: if topic filter yields empty, retry without topic (keep scheme).
    Wrong-scheme: drop hits that disagree with detected scheme_id.
    """
    settings = settings or get_settings()
    top_k = top_k if top_k is not None else settings.retrieval_child_top_k
    rrf_k = rrf_k if rrf_k is not None else settings.retrieval_rrf_k
    qvec = _embed_for_index(query, dense, meta, settings)

    scheme_id = signals.scheme_id
    topic = signals.topic

    hits = hybrid_search(
        query,
        children,
        bm25,
        dense,
        scheme_id=scheme_id,
        topic=topic,
        top_k=top_k,
        rrf_k=rrf_k,
        query_vector=qvec,
    )

    if not hits and soft_topic_retry and topic is not None:
        hits = hybrid_search(
            query,
            children,
            bm25,
            dense,
            scheme_id=scheme_id,
            topic=None,
            top_k=top_k,
            rrf_k=rrf_k,
            query_vector=qvec,
        )

    if scheme_id:
        hits = [h for h in hits if h.get("scheme_id") == scheme_id]

    # Never surface performance-only on FACTUAL (defense in depth)
    hits = [h for h in hits if not h.get("is_performance_only")]
    return hits


# Re-export for tests / smoke compatibility
__all__ = ["retrieve_children", "hybrid_search", "rrf_fuse"]
