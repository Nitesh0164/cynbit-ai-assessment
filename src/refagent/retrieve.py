"""Knowledge base loading and BM25 retrieval.

BM25 is implemented directly: the knowledge base is small, retrieval quality is not what this
project measures, and it avoids embeddings and their cost.
"""

from __future__ import annotations

import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

import yaml

from agentgauge.textutil import content_words


class KnowledgeBase:
    def __init__(self, entries: list[dict], k1: float = 1.5, b: float = 0.75) -> None:
        self.entries = entries
        self.k1, self.b = k1, b
        self._docs = [Counter(content_words(e["text"])) for e in entries]
        self._lengths = [sum(d.values()) for d in self._docs]
        self._avg_len = sum(self._lengths) / max(len(self._lengths), 1)
        df: Counter[str] = Counter()
        for doc in self._docs:
            df.update(doc.keys())
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    @classmethod
    def load(cls, path: Path) -> KnowledgeBase:
        entries = yaml.safe_load(path.read_text(encoding="utf-8"))
        ids = [e["id"] for e in entries]
        if len(ids) != len(set(ids)):
            raise ValueError("Knowledge base ids must be unique")
        return cls(entries)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        terms = content_words(query)
        scores = []
        for i, doc in enumerate(self._docs):
            score = 0.0
            for term in terms:
                tf = doc.get(term, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * self._lengths[i] / self._avg_len)
                    score += self._idf.get(term, 0.0) * tf * (self.k1 + 1) / norm
            scores.append((score, -i))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [dict(self.entries[i]) for i in ranked]


@lru_cache
def load_kb(path: str) -> KnowledgeBase:
    return KnowledgeBase.load(Path(path))
