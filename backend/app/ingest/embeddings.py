"""Child-chunk embedding per docs/embeddingstrategy.md."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from app.config import Settings
from app.ingest.dense import TfidfIndex
from app.ingest.ids import normalize_ws

logger = logging.getLogger(__name__)

LOCAL_MINILM_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
HASHING_MODEL = "hashing_local_v1"
HASHING_DIM = 384
_TOKEN = re.compile(r"[a-z0-9%₹]+", re.I)


def embed_input_text(child: dict[str, Any]) -> str:
    """Structured prefix so dense search separates scheme/topic."""
    aliases = "|".join(child.get("scheme_aliases") or [])
    return normalize_ws(
        f"topic={child.get('topic', '')}; "
        f"scheme={child.get('scheme_id', '')}; "
        f"aliases={aliases}; "
        f"{child.get('text', '')}"
    )


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _effective_api_key(settings: Settings) -> str:
    """Embedding key only — do not reuse Groq LLM keys (Groq has no embed API)."""
    emb = (settings.embedding_api_key or "").strip()
    if emb:
        return emb
    # Legacy: reuse LLM key only when it points at an OpenAI-style embed host
    base = (settings.llm_base_url or "").lower()
    if "groq.com" in base:
        return ""
    return (settings.llm_api_key or "").strip()


def resolve_backend(settings: Settings) -> str:
    """
    auto priority (embeddingstrategy.md):
      1) openai if API key present
      2) local_minilm if sentence-transformers installed
      3) hashing_local (pure Python dense vectors — no network)
      4) tfidf_local last resort
    """
    mode = (getattr(settings, "embedding_backend", None) or "auto").lower()
    if mode in {"tfidf_local", "openai", "local_minilm", "hashing_local"}:
        if mode == "openai" and not _effective_api_key(settings):
            raise RuntimeError("EMBEDDING_BACKEND=openai but no API key is set")
        if mode == "local_minilm":
            try:
                import sentence_transformers  # noqa: F401
            except ImportError as exc:
                raise RuntimeError(
                    "EMBEDDING_BACKEND=local_minilm requires sentence-transformers"
                ) from exc
        return mode
    # auto
    if _effective_api_key(settings):
        return "openai"
    try:
        import sentence_transformers  # noqa: F401

        return "local_minilm"
    except ImportError:
        return "hashing_local"


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _hashing_embed(text: str, dim: int = HASHING_DIM) -> list[float]:
    """Signed feature-hashing dense embed (offline, no deps)."""
    tokens = [t.lower() for t in _TOKEN.findall(text)]
    vec = [0.0] * dim
    for i, tok in enumerate(tokens):
        grams = [tok]
        if i + 1 < len(tokens):
            grams.append(f"{tok}_{tokens[i + 1]}")
        for gram in grams:
            digest = hashlib.sha256(gram.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] & 1) else -1.0
            vec[idx] += sign
    return _l2_normalize(vec)


def _hashing_embed_batch(texts: list[str]) -> list[list[float]]:
    return [_hashing_embed(t) for t in texts]


class EmbeddingCache:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._data: dict[str, Any] = {"entries": {}}
        if path.exists():
            self._data = json.loads(path.read_text(encoding="utf-8"))
            self._data.setdefault("entries", {})

    def get(self, chunk_id: str, model: str, fp: str) -> list[float] | None:
        key = f"{model}:{chunk_id}"
        entry = self._data["entries"].get(key)
        if entry and entry.get("fingerprint") == fp:
            return entry["vector"]
        return None

    def put(self, chunk_id: str, model: str, fp: str, vector: list[float]) -> None:
        key = f"{model}:{chunk_id}"
        self._data["entries"][key] = {
            "chunk_id": chunk_id,
            "model": model,
            "fingerprint": fp,
            "vector": vector,
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def _openai_embed_batch(
    texts: list[str],
    *,
    api_key: str,
    base_url: str,
    model: str,
) -> list[list[float]]:
    import time

    url = base_url.rstrip("/") + "/embeddings"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"model": model, "input": texts}
    last_exc: Exception | None = None
    with httpx.Client(timeout=120.0) as client:
        for attempt in range(5):
            res = client.post(url, headers=headers, json=payload)
            if res.status_code == 429:
                wait = min(2**attempt, 20)
                time.sleep(wait)
                last_exc = httpx.HTTPStatusError(
                    f"429 Too Many Requests (retry {attempt + 1}/5)",
                    request=res.request,
                    response=res,
                )
                continue
            res.raise_for_status()
            data = res.json()["data"]
            data = sorted(data, key=lambda d: d["index"])
            return [_l2_normalize(d["embedding"]) for d in data]
    assert last_exc is not None
    raise last_exc


@lru_cache(maxsize=1)
def _minilm_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(LOCAL_MINILM_MODEL)


def _minilm_embed_batch(texts: list[str]) -> list[list[float]]:
    model = _minilm_model()
    arr = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [list(map(float, row)) for row in arr]


def _model_for_backend(backend: str, settings: Settings) -> str:
    if backend == "openai":
        return settings.embedding_model
    if backend == "local_minilm":
        return LOCAL_MINILM_MODEL
    if backend == "hashing_local":
        return HASHING_MODEL
    return "tfidf_local"


def _embed_batch_for_backend(
    texts: list[str],
    *,
    backend: str,
    settings: Settings,
    model_name: str,
) -> list[list[float]]:
    if backend == "openai":
        return _openai_embed_batch(
            texts,
            api_key=_effective_api_key(settings),
            base_url=settings.embedding_base_url,
            model=model_name,
        )
    if backend == "local_minilm":
        return _minilm_embed_batch(texts)
    if backend == "hashing_local":
        return _hashing_embed_batch(texts)
    raise ValueError(f"Unsupported neural backend: {backend}")


def _embed_children_neural(
    children: list[dict[str, Any]],
    texts: list[str],
    ids: list[str],
    *,
    backend: str,
    settings: Settings,
    cache_path: Path,
    batch: int,
) -> dict[str, Any]:
    model = _model_for_backend(backend, settings)
    cache = EmbeddingCache(cache_path)
    vectors: list[list[float] | None] = [None] * len(children)
    to_embed_idx: list[int] = []

    for i, (child, text) in enumerate(zip(children, texts, strict=True)):
        fp = fingerprint(text)
        cached = cache.get(child["chunk_id"], model, fp)
        if cached is not None:
            vectors[i] = cached
        else:
            to_embed_idx.append(i)

    for start in range(0, len(to_embed_idx), batch):
        batch_idxs = to_embed_idx[start : start + batch]
        batch_texts = [texts[i] for i in batch_idxs]
        batch_vecs = _embed_batch_for_backend(
            batch_texts, backend=backend, settings=settings, model_name=model
        )
        for i, vec in zip(batch_idxs, batch_vecs, strict=True):
            vectors[i] = vec
            cache.put(children[i]["chunk_id"], model, fingerprint(texts[i]), vec)

    if to_embed_idx:
        cache.save()

    if any(v is None for v in vectors):
        raise RuntimeError("Embedding produced null vectors")

    dims = len(vectors[0])  # type: ignore[arg-type]
    return {
        "backend": backend,
        "model": model,
        "metric": "cosine",
        "dimensions": dims,
        "ids": ids,
        "vectors": vectors,
        "cache_hits": len(children) - len(to_embed_idx),
        "cache_misses": len(to_embed_idx),
    }


def embed_children(
    children: list[dict[str, Any]],
    settings: Settings,
    cache_path: Path,
    batch_size: int | None = None,
) -> dict[str, Any]:
    """Embed children; returns dense payload for store.py."""
    backend = resolve_backend(settings)
    texts = [embed_input_text(c) for c in children]
    ids = [c["chunk_id"] for c in children]
    batch = batch_size or getattr(settings, "embedding_batch_size", 64)

    if backend == "tfidf_local":
        tfidf = TfidfIndex()
        tfidf.fit(texts, ids)
        return {
            "backend": "tfidf_local",
            "model": "tfidf_local",
            "metric": "cosine",
            "dimensions": None,
            **tfidf.to_dict(),
        }

    try:
        return _embed_children_neural(
            children,
            texts,
            ids,
            backend=backend,
            settings=settings,
            cache_path=cache_path,
            batch=batch,
        )
    except Exception as exc:
        # Rate limits / transient API failures → local dense when allowed.
        allow = bool(getattr(settings, "allow_fallback_embeddings", True))
        if backend == "openai" and allow:
            logger.warning(
                "OpenAI embed failed (%s); falling back to hashing_local",
                exc,
            )
            return _embed_children_neural(
                children,
                texts,
                ids,
                backend="hashing_local",
                settings=settings,
                cache_path=cache_path,
                batch=batch,
            )
        raise


class DenseVectorIndex:
    """Cosine search over L2-normalized dense vectors."""

    def __init__(self, ids: list[str], vectors: list[list[float]]) -> None:
        self.ids = ids
        self.vectors = vectors

    def query(self, vector: list[float], top_k: int = 5) -> list[tuple[str, float]]:
        q = _l2_normalize(vector)
        scored = [
            (self.ids[i], sum(a * b for a, b in zip(q, self.vectors[i], strict=False)))
            for i in range(len(self.ids))
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DenseVectorIndex:
        return cls(ids=data["ids"], vectors=data["vectors"])


def embed_query(text: str, settings: Settings, meta: dict[str, Any]) -> Any:
    """Embed a query with the same backend/model as the active index."""
    backend = meta.get("embedding_backend") or meta.get("backend") or "tfidf_local"
    if backend == "tfidf_local":
        return text
    model = meta.get("embedding_model") or _model_for_backend(backend, settings)
    vecs = _embed_batch_for_backend(
        [text], backend=backend, settings=settings, model_name=model
    )
    return vecs[0]
