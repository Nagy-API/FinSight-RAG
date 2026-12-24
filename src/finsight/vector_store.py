from __future__ import annotations

import hashlib

from .embeddings import SentenceTransformerEmbeddings
from .schemas import DocumentChunk, RetrievalHit


class ChromaVectorStore:
    def __init__(self, path: str, collection_name: str, embeddings: SentenceTransformerEmbeddings):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("chromadb is required for dense retrieval.") from exc
        self.embeddings = embeddings
        self.client = chromadb.PersistentClient(path=path)
        metadata = {"hnsw:space": "cosine", "embedding_model": embeddings.model_name}
        self.collection = self.client.get_or_create_collection(
            name=collection_name, metadata=metadata
        )
        # Vectors from different models are not comparable and may differ in size, so
        # an index built by another (or an unrecorded) model is rebuilt from the corpus.
        if (self.collection.metadata or {}).get("embedding_model") != embeddings.model_name:
            self.client.delete_collection(collection_name)
            self.collection = self.client.create_collection(
                name=collection_name, metadata=metadata
            )

    def sync(self, chunks: list[DocumentChunk], batch_size: int = 64) -> int:
        snapshot = self.collection.get(include=["metadatas"])
        existing = set(snapshot.get("ids", []))
        stored_hashes = {
            chunk_id: (metadata or {}).get("content_hash")
            for chunk_id, metadata in zip(
                snapshot.get("ids", []), snapshot.get("metadatas", []) or []
            )
        }
        current = {chunk.chunk_id for chunk in chunks}
        stale = sorted(existing - current)
        if stale:
            self.collection.delete(ids=stale)

        content_hashes = {
            chunk.chunk_id: hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
            for chunk in chunks
        }
        pending = [
            chunk
            for chunk in chunks
            if stored_hashes.get(chunk.chunk_id) != content_hashes[chunk.chunk_id]
        ]
        for offset in range(0, len(pending), batch_size):
            batch = pending[offset : offset + batch_size]
            self.collection.upsert(
                ids=[chunk.chunk_id for chunk in batch],
                documents=[chunk.text for chunk in batch],
                metadatas=[
                    chunk.metadata() | {"content_hash": content_hashes[chunk.chunk_id]}
                    for chunk in batch
                ],
                embeddings=self.embeddings.embed_documents([chunk.text for chunk in batch]),
            )
        return len(pending)

    def search(self, query: str, corpus_by_id: dict[str, DocumentChunk], k: int) -> list[RetrievalHit]:
        if self.collection.count() == 0:
            return []
        result = self.collection.query(
            query_embeddings=[self.embeddings.embed_query(query)],
            n_results=min(k, self.collection.count()),
            include=["distances", "metadatas", "documents"],
        )
        hits: list[RetrievalHit] = []
        for rank, (chunk_id, distance) in enumerate(
            zip(result["ids"][0], result["distances"][0]), 1
        ):
            chunk = corpus_by_id.get(chunk_id)
            if chunk is not None:
                hits.append(
                    RetrievalHit(
                        chunk=chunk,
                        score=max(0.0, 1.0 - float(distance)),
                        rank=rank,
                        retrievers=["dense"],
                    )
                )
        return hits
