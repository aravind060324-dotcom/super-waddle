"""Load active hybrid index for query-time retrieval."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.config import Settings, get_settings
from app.ingest.store import load_active


@lru_cache
def _load_cached(index_dir: str) -> dict[str, Any]:
    from pathlib import Path

    return load_active(Path(index_dir))


def get_active_index(settings: Settings | None = None) -> dict[str, Any]:
    """Return children, parents, bm25, dense, meta from active store."""
    settings = settings or get_settings()
    return _load_cached(str(settings.index_path))


def clear_index_cache() -> None:
    _load_cached.cache_clear()


def parents_by_id(parents: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {p["parent_id"]: p for p in parents}
