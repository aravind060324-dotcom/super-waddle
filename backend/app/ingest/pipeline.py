"""Phase 1 ingest pipeline: chunk → validate → embed → stage → swap."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT, get_settings
from app.ingest.bm25 import BM25Index
from app.ingest.chunker import build_chunks_from_cleaned
from app.ingest.dense import TfidfIndex
from app.ingest.embeddings import DenseVectorIndex
from app.ingest.retrieve_smoke import smoke_expense_ratio_large_cap
from app.ingest.store import atomic_swap, build_and_write_index, load_active
from app.ingest.validate import validate_chunks


def _load_dense_for_smoke(staging: Path, meta: dict[str, Any]) -> Any:
    backend = meta.get("embedding_backend", "tfidf_local")
    if backend in ("openai", "local_minilm", "hashing_local"):
        dense_raw = json.loads((staging / "dense_vectors.json").read_text(encoding="utf-8"))
        if dense_raw.get("vectors"):
            return DenseVectorIndex.from_dict(dense_raw)
    dense_raw = json.loads((staging / "dense_tfidf.json").read_text(encoding="utf-8"))
    return TfidfIndex.from_dict(
        {
            "ids": dense_raw["ids"],
            "vectors": dense_raw["vectors"],
            "idf": dense_raw["idf"],
        }
    )


def run_ingest(project_root: Path | None = None) -> dict[str, Any]:
    root = project_root or PROJECT_ROOT
    settings = get_settings()
    cleaned_dir = root / "data" / "corpus" / "cleaned"
    registry_path = root / "data" / "registry" / "sources.json"
    index_dir = settings.index_path
    staging = index_dir / "staging"
    active = index_dir / "active"

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    scheme_ids = [s["scheme_id"] for s in registry["schemes"]]

    children, parents = build_chunks_from_cleaned(cleaned_dir, registry_path)
    report = validate_chunks(children, parents, scheme_ids)

    if not report["ok"]:
        try:
            meta = build_and_write_index(staging, children, parents, report, settings)
        except Exception as exc:  # noqa: BLE001 — surface embed errors
            return {
                "swapped": False,
                "reason": "validation_failed_and_index_write_error",
                "error": str(exc),
                "report": report,
            }
        return {
            "swapped": False,
            "reason": "validation_failed",
            "report": report,
            "staging": str(staging),
            "embedding_backend": meta.get("embedding_backend"),
        }

    try:
        meta = build_and_write_index(staging, children, parents, report, settings)
    except Exception as exc:  # noqa: BLE001
        return {
            "swapped": False,
            "reason": "embed_failed",
            "error": str(exc),
            "report": report,
        }

    bm25 = BM25Index.from_dict(json.loads((staging / "bm25.json").read_text(encoding="utf-8")))
    dense = _load_dense_for_smoke(staging, meta)
    smoke = smoke_expense_ratio_large_cap(
        children, bm25, dense, settings=settings, meta=meta
    )
    report["smoke"] = smoke
    if not smoke["ok"]:
        return {
            "swapped": False,
            "reason": "smoke_failed",
            "report": report,
            "staging": str(staging),
            "embedding_backend": meta.get("embedding_backend"),
        }

    (staging / "coverage_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    atomic_swap(staging, active)

    return {
        "swapped": True,
        "active": str(active),
        "report": report,
        "child_count": len(children),
        "parent_count": len(parents),
        "embedding_backend": meta.get("embedding_backend"),
        "embedding_model": meta.get("embedding_model"),
        "cache_hits": meta.get("cache_hits"),
        "cache_misses": meta.get("cache_misses"),
    }


def smoke_active() -> dict[str, Any]:
    settings = get_settings()
    data = load_active(settings.index_path)
    return smoke_expense_ratio_large_cap(
        data["children"],
        data["bm25"],
        data["dense"],
        settings=settings,
        meta=data.get("meta"),
    )
