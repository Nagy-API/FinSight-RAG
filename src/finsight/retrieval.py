from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable

from .chunking import normalize_query_terms
from .schemas import DocumentChunk, RetrievalHit


class BM25Retriever:
    def __init__(self, chunks: list[DocumentChunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.tokens = [normalize_query_terms(chunk.text) for chunk in chunks]
        self.term_frequencies = [Counter(tokens) for tokens in self.tokens]
        self.avg_length = sum(map(len, self.tokens)) / max(1, len(self.tokens))
        document_frequency: Counter[str] = Counter()
        for tokens in self.tokens:
            document_frequency.update(set(tokens))
        count = len(chunks)
        self.idf = {
            term: math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequency.items()
        }

    def search(self, query: str, k: int = 10) -> list[RetrievalHit]:
        query_terms = normalize_query_terms(query)
        scores: list[tuple[float, int]] = []
        for index, frequencies in enumerate(self.term_frequencies):
            length = len(self.tokens[index])
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * length / max(1.0, self.avg_length)
                )
                score += self.idf.get(term, 0.0) * frequency * (self.k1 + 1) / denominator
            if score > 0:
                scores.append((score, index))
        scores.sort(reverse=True)
        return [
            RetrievalHit(
                chunk=self.chunks[index], score=score, rank=rank, retrievers=["bm25"]
            )
            for rank, (score, index) in enumerate(scores[:k], 1)
        ]


def reciprocal_rank_fusion(
    result_lists: list[list[RetrievalHit]], k: int = 60, limit: int = 10
) -> list[RetrievalHit]:
    fused_scores: defaultdict[str, float] = defaultdict(float)
    hits_by_id: dict[str, RetrievalHit] = {}
    retrievers: defaultdict[str, set[str]] = defaultdict(set)
    for results in result_lists:
        for rank, hit in enumerate(results, 1):
            chunk_id = hit.chunk.chunk_id
            fused_scores[chunk_id] += 1.0 / (k + rank)
            hits_by_id[chunk_id] = hit
            retrievers[chunk_id].update(hit.retrievers)
    ranked = sorted(fused_scores, key=fused_scores.get, reverse=True)[:limit]
    return [
        RetrievalHit(
            chunk=hits_by_id[chunk_id].chunk,
            score=fused_scores[chunk_id],
            rank=rank,
            retrievers=sorted(retrievers[chunk_id]),
        )
        for rank, chunk_id in enumerate(ranked, 1)
    ]


FINANCIAL_EXPANSIONS = {
    "revenue": "net sales turnover",
    "sales": "revenue net sales",
    "profit": "net income earnings",
    "cash": "cash equivalents liquidity",
    "debt": "term debt commercial paper liabilities",
    "margin": "gross margin operating margin",
}

# Common investor-facing names that differ from the legal company name in filings.
COMPANY_ALIASES = {
    "apple": "AAPL",
    "alphabet": "GOOGL",
    "google": "GOOGL",
    "amazon": "AMZN",
    "aws": "AMZN",
    "meta": "META",
    "facebook": "META",
    "microsoft": "MSFT",
}


def infer_company_tickers(query: str, chunks: list[DocumentChunk]) -> set[str]:
    """Infer explicit company constraints from a user question when possible."""
    normalized_query = query.lower()
    matched = {
        ticker
        for alias, ticker in COMPANY_ALIASES.items()
        if re.search(rf"\b{re.escape(alias)}\b", normalized_query)
    }
    for chunk in chunks:
        ticker = chunk.ticker.upper()
        if re.search(rf"\b{re.escape(ticker.lower())}\b", normalized_query):
            matched.add(ticker)
        company = re.sub(r"\b(incorporated|inc|corp|corporation|ltd|llc)\b", "", chunk.company.lower())
        company = re.sub(r"[^a-z0-9 ]", " ", company)
        company = " ".join(company.split())
        if company and company in normalized_query:
            matched.add(ticker)
    return matched


def filter_hits_by_ticker(
    hits: list[RetrievalHit], tickers: set[str], limit: int
) -> list[RetrievalHit]:
    """Keep explicitly requested companies while restoring stable ranks."""
    if not tickers:
        return hits[:limit]
    filtered = [hit for hit in hits if hit.chunk.ticker.upper() in tickers][:limit]
    return [
        RetrievalHit(
            chunk=hit.chunk,
            score=hit.score,
            rank=rank,
            retrievers=hit.retrievers,
        )
        for rank, hit in enumerate(filtered, 1)
    ]


def expand_query(query: str) -> list[str]:
    lowered = query.lower()
    additions = [terms for key, terms in FINANCIAL_EXPANSIONS.items() if key in lowered]
    variants = [query]
    if additions:
        variants.append(f"{query} {' '.join(additions)}")
    return variants


class HybridRetriever:
    def __init__(
        self,
        sparse: BM25Retriever,
        dense_search: Callable[[str, int], list[RetrievalHit]],
        *,
        rrf_k: int = 60,
    ) -> None:
        self.sparse = sparse
        self.dense_search = dense_search
        self.rrf_k = rrf_k

    def search(
        self, query: str, *, dense_k: int = 12, sparse_k: int = 12, final_k: int = 5
    ) -> tuple[list[RetrievalHit], list[str]]:
        variants = expand_query(query)
        result_lists: list[list[RetrievalHit]] = []
        for variant in variants:
            result_lists.append(self.dense_search(variant, dense_k))
            result_lists.append(self.sparse.search(variant, sparse_k))
        return reciprocal_rank_fusion(result_lists, self.rrf_k, final_k), variants


class CrossEncoderReranker:
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError("sentence-transformers is required for re-ranking.") from exc
        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, hits: list[RetrievalHit], top_k: int) -> list[RetrievalHit]:
        if not hits:
            return []
        scores = self.model.predict([(query, hit.chunk.text) for hit in hits])
        ordered = sorted(zip(scores, hits), key=lambda pair: float(pair[0]), reverse=True)[:top_k]
        return [
            RetrievalHit(
                chunk=hit.chunk,
                score=float(score),
                rank=rank,
                retrievers=hit.retrievers + ["cross-encoder"],
            )
            for rank, (score, hit) in enumerate(ordered, 1)
        ]
