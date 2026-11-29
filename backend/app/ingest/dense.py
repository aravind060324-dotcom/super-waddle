"""Local TF-IDF dense vectors (fallback when embedding API key absent)."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from app.ingest.bm25 import tokenize


class TfidfIndex:
    def __init__(self) -> None:
        self.ids: list[str] = []
        self.vectors: list[dict[str, float]] = []
        self.idf: dict[str, float] = {}

    def fit(self, texts: list[str], ids: list[str]) -> None:
        self.ids = ids
        docs = [tokenize(t) for t in texts]
        df: Counter[str] = Counter()
        for d in docs:
            for term in set(d):
                df[term] += 1
        n = len(docs)
        self.idf = {t: math.log((n + 1) / (df[t] + 1)) + 1.0 for t in df}
        self.vectors = []
        for d in docs:
            tf = Counter(d)
            length = len(d) or 1
            vec = {t: (tf[t] / length) * self.idf[t] for t in tf if t in self.idf}
            self.vectors.append(_l2_normalize(vec))

    def query(self, text: str, top_k: int = 5) -> list[tuple[str, float]]:
        q = tokenize(text)
        tf = Counter(q)
        length = len(q) or 1
        qv = _l2_normalize({t: (tf[t] / length) * self.idf[t] for t in tf if t in self.idf})
        scored = [(self.ids[i], _dot(qv, self.vectors[i])) for i in range(len(self.ids))]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def to_dict(self) -> dict[str, Any]:
        return {"ids": self.ids, "vectors": self.vectors, "idf": self.idf}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TfidfIndex:
        idx = cls()
        idx.ids = data["ids"]
        idx.vectors = data["vectors"]
        idx.idf = data["idf"]
        return idx


def _l2_normalize(vec: dict[str, float]) -> dict[str, float]:
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {k: v / norm for k, v in vec.items()}


def _dot(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())
