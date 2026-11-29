"""Minimal BM25 index (no extra dependency)."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

_TOKEN = re.compile(r"[a-z0-9%₹]+", re.I)


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs: list[list[str]] = []
        self.doc_lens: list[int] = []
        self.avgdl = 0.0
        self.df: Counter[str] = Counter()
        self.ids: list[str] = []

    def fit(self, texts: list[str], ids: list[str]) -> None:
        self.ids = ids
        self.docs = [tokenize(t) for t in texts]
        self.doc_lens = [len(d) for d in self.docs]
        self.avgdl = sum(self.doc_lens) / max(len(self.doc_lens), 1)
        self.df = Counter()
        for d in self.docs:
            for term in set(d):
                self.df[term] += 1

    def _idf(self, term: str) -> float:
        n = len(self.docs)
        df = self.df.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def score(self, query: str) -> list[tuple[str, float]]:
        q_terms = tokenize(query)
        scores: list[tuple[str, float]] = []
        for i, doc in enumerate(self.docs):
            tf = Counter(doc)
            dl = self.doc_lens[i]
            s = 0.0
            for term in q_terms:
                if term not in tf:
                    continue
                idf = self._idf(term)
                freq = tf[term]
                denom = freq + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1e-9))
                s += idf * (freq * (self.k1 + 1)) / denom
            scores.append((self.ids[i], s))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores

    def to_dict(self) -> dict[str, Any]:
        return {
            "k1": self.k1,
            "b": self.b,
            "ids": self.ids,
            "docs": self.docs,
            "doc_lens": self.doc_lens,
            "avgdl": self.avgdl,
            "df": dict(self.df),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BM25Index:
        idx = cls(k1=data["k1"], b=data["b"])
        idx.ids = data["ids"]
        idx.docs = data["docs"]
        idx.doc_lens = data["doc_lens"]
        idx.avgdl = data["avgdl"]
        idx.df = Counter(data["df"])
        return idx
