"""Hybrid search: BM25 (чистый Python) + "dense" ранжирование + Reciprocal Rank Fusion.

RRF: score(d) = sum_i 1 / (k + rank_i(d)),  k = 60, rank с 1.
"""

import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[\w%]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


class BM25:
    def __init__(self, docs: dict[str, str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = {doc_id: tokenize(text) for doc_id, text in docs.items()}
        self.avgdl = sum(len(t) for t in self.docs.values()) / len(self.docs)
        df = Counter()
        for toks in self.docs.values():
            df.update(set(toks))
        n = len(self.docs)
        # Okapi BM25 idf (с +1 внутри log, чтобы не уходить в минус)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str, doc_id: str) -> float:
        toks = self.docs[doc_id]
        tf = Counter(toks)
        dl = len(toks)
        s = 0.0
        for q in tokenize(query):
            if q not in tf:
                continue
            f = tf[q]
            s += self.idf[q] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def rank(self, query: str) -> list[str]:
        scored = [(self.score(query, d), d) for d in self.docs]
        return [d for s, d in sorted(scored, key=lambda x: (-x[0], x[1])) if s > 0]


def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: (-x[1], x[0]))


# Игрушечный корпус: фрагменты финансовой отчётности
CORPUS = {
    "10k-revenue": "Total revenue increased 12% to $4,210 million driven by subscription growth",
    "10k-risk": "Risk factors: interest rate changes may affect our revenue and liquidity",
    "10k-netincome": "Net income was $612 million compared to $540 million in the prior year",
    "call-q4": "On the earnings call the CFO said top line growth will slow next year",
    "ifrs-revenue": "Выручка группы по МСФО выросла на 9% до 310 млрд рублей",
}

# "Dense" ранжирование: в реальности — косинус эмбеддингов. Здесь — заранее заданный порядок,
# который ловит семантику ("top line" == revenue, "выручка" == revenue), но не точные числа.
FAKE_DENSE = {
    "revenue growth": ["call-q4", "10k-revenue", "ifrs-revenue", "10k-risk", "10k-netincome"],
}


def hybrid(query: str, k: int = 60) -> list[tuple[str, float]]:
    bm25 = BM25(CORPUS).rank(query)
    dense = FAKE_DENSE.get(query, [])
    return rrf([bm25, dense], k=k)


if __name__ == "__main__":
    q = "revenue growth"
    print("BM25 :", BM25(CORPUS).rank(q))
    print("Dense:", FAKE_DENSE[q])
    for doc_id, s in hybrid(q):
        print(f"  {s:.5f}  {doc_id}")
