"""Persist staging/active index artifacts."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from app.config import Settings
from app.ingest.bm25 import BM25Index
from app.ingest.dense import TfidfIndex
from app.ingest.embeddings import DenseVectorIndex, embed_children


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_and_write_index(
    staging_dir: Path,
    children: list[dict],
    parents: list[dict],
    report: dict,
    settings: Settings,
) -> dict[str, Any]:
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    write_json(staging_dir / "children.json", children)
    write_json(staging_dir / "parents.json", parents)
    write_json(staging_dir / "coverage_report.json", report)

    # BM25 always on topic+text (keyword path)
    bm25_texts = [f"{c['topic']} {c['text']}" for c in children]
    ids = [c["chunk_id"] for c in children]
    bm25 = BM25Index()
    bm25.fit(bm25_texts, ids)
    write_json(staging_dir / "bm25.json", bm25.to_dict())

    cache_path = staging_dir.parent / "embedding_cache.json"
    dense_payload = embed_children(children, settings, cache_path)
    backend = dense_payload["backend"]

    # Always keep TF-IDF companion for offline hybrid / debugging
    tfidf = TfidfIndex()
    from app.ingest.embeddings import embed_input_text

    tfidf.fit([embed_input_text(c) for c in children], ids)
    write_json(
        staging_dir / "dense_tfidf.json",
        {"backend": "tfidf_local", "model": "tfidf_local", **tfidf.to_dict()},
    )

    if backend in ("openai", "local_minilm", "hashing_local") and dense_payload.get(
        "vectors"
    ):
        write_json(
            staging_dir / "dense_vectors.json",
            {
                "backend": dense_payload["backend"],
                "model": dense_payload["model"],
                "dimensions": dense_payload["dimensions"],
                "metric": dense_payload["metric"],
                "ids": dense_payload["ids"],
                "vectors": dense_payload["vectors"],
            },
        )
    else:
        # Point primary dense at TF-IDF file for loaders
        write_json(
            staging_dir / "dense_vectors.json",
            {
                "backend": "tfidf_local",
                "model": "tfidf_local",
                "dimensions": None,
                "metric": "cosine",
                "note": "Primary dense is TF-IDF; see dense_tfidf.json",
            },
        )

    meta = {
        "embedding_backend": backend,
        "embedding_model": dense_payload.get("model"),
        "embedding_dimensions": dense_payload.get("dimensions"),
        "embedding_metric": "cosine",
        "child_count": len(children),
        "parent_count": len(parents),
        "hybrid": True,
        "cache_hits": dense_payload.get("cache_hits"),
        "cache_misses": dense_payload.get("cache_misses"),
    }
    write_json(staging_dir / "meta.json", meta)
    return meta


def atomic_swap(staging_dir: Path, active_dir: Path) -> None:
    backup = active_dir.parent / "active.bak"
    if backup.exists():
        shutil.rmtree(backup)
    if active_dir.exists():
        active_dir.rename(backup)
    staging_dir.rename(active_dir)
    if backup.exists():
        shutil.rmtree(backup)


def load_active(index_dir: Path) -> dict[str, Any]:
    active = index_dir / "active"
    children = json.loads((active / "children.json").read_text(encoding="utf-8"))
    parents = json.loads((active / "parents.json").read_text(encoding="utf-8"))
    bm25 = BM25Index.from_dict(json.loads((active / "bm25.json").read_text(encoding="utf-8")))
    meta = json.loads((active / "meta.json").read_text(encoding="utf-8"))

    backend = meta.get("embedding_backend", "tfidf_local")
    if backend in ("openai", "local_minilm", "hashing_local") and (
        active / "dense_vectors.json"
    ).exists():
        dense_raw = json.loads((active / "dense_vectors.json").read_text(encoding="utf-8"))
        if dense_raw.get("vectors"):
            dense: Any = DenseVectorIndex.from_dict(dense_raw)
        else:
            dense_raw = json.loads((active / "dense_tfidf.json").read_text(encoding="utf-8"))
            dense = TfidfIndex.from_dict(
                {
                    "ids": dense_raw["ids"],
                    "vectors": dense_raw["vectors"],
                    "idf": dense_raw["idf"],
                }
            )
            backend = "tfidf_local"
    else:
        dense_raw = json.loads((active / "dense_tfidf.json").read_text(encoding="utf-8"))
        dense = TfidfIndex.from_dict(
            {
                "ids": dense_raw["ids"],
                "vectors": dense_raw["vectors"],
                "idf": dense_raw["idf"],
            }
        )

    return {
        "children": children,
        "parents": parents,
        "bm25": bm25,
        "dense": dense,
        "meta": meta,
        "dense_backend": backend,
    }
