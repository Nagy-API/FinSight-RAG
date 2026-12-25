from __future__ import annotations

import time

from .config import Settings
from .corpus import load_corpus
from .embeddings import load_embeddings
from .generation import GroqGenerator, build_sources, join_sources
from .query_language import to_search_query
from .retrieval import (
    BM25Retriever,
    CrossEncoderReranker,
    HybridRetriever,
    filter_hits_by_ticker,
    infer_company_tickers,
)
from .schemas import DocumentChunk, RAGAnswer, RetrievalHit
from .vector_store import ChromaVectorStore


class FinSightRAG:
    def __init__(self, settings: Settings | None = None, *, enable_dense: bool = True) -> None:
        self.settings = settings or Settings.from_env()
        self.settings.ensure_directories()
        self.chunks = load_corpus(self.settings.processed_dir)
        if not self.chunks:
            raise ValueError("The corpus is empty. Ingest at least one report before starting FinSight.")
        self.by_id: dict[str, DocumentChunk] = {chunk.chunk_id: chunk for chunk in self.chunks}
        self.sparse = BM25Retriever(self.chunks)
        self.vector_store: ChromaVectorStore | None = None
        if enable_dense:
            embeddings = load_embeddings(self.settings.embedding_model)
            self.vector_store = ChromaVectorStore(
                str(self.settings.chroma_dir), self.settings.collection_name, embeddings
            )
            self.vector_store.sync(self.chunks)

    def warm_up(self) -> None:
        """Load the embedding model now instead of during the first question."""
        self._dense_search("warm up", 1)

    def _dense_search(self, query: str, k: int) -> list[RetrievalHit]:
        if self.vector_store is None:
            return []
        return self.vector_store.search(query, self.by_id, k)

    def retrieve(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        rerank: bool = False,
    ) -> tuple[list[RetrievalHit], list[str]]:
        top_k = top_k or self.settings.final_k
        candidate_k = max(top_k * 4, self.settings.dense_candidates)
        query = to_search_query(query)
        company_tickers = infer_company_tickers(query, self.chunks)
        if mode == "sparse":
            hits, variants = self.sparse.search(query, candidate_k), [query]
        elif mode == "dense":
            hits, variants = self._dense_search(query, candidate_k), [query]
        else:
            retriever = HybridRetriever(self.sparse, self._dense_search, rrf_k=self.settings.rrf_k)
            hits, variants = retriever.search(
                query,
                dense_k=candidate_k,
                sparse_k=max(top_k * 4, self.settings.sparse_candidates),
                final_k=candidate_k,
            )
        hits = filter_hits_by_ticker(hits, company_tickers, candidate_k)
        if rerank:
            hits = CrossEncoderReranker().rerank(query, hits, top_k)
        return hits[:top_k], variants

    def ask(
        self,
        question: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        rerank: bool = False,
    ) -> RAGAnswer:
        started = time.perf_counter()
        hits, variants = self.retrieve(question, mode=mode, top_k=top_k, rerank=rerank)
        sources = build_sources(hits, self.settings.max_context_characters)
        context = join_sources(sources)
        generator = GroqGenerator(self.settings.groq_api_key or "", self.settings.groq_model)
        answer = generator.generate(question, context)
        return RAGAnswer(
            question=question,
            answer=answer,
            hits=hits,
            sources=sources,
            query_variants=variants,
            model=self.settings.groq_model,
            diagnostics={
                "latency_seconds": round(time.perf_counter() - started, 3),
                "context_characters": len(context),
                "retrieval_mode": mode,
            },
        )
