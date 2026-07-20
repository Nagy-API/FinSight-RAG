from __future__ import annotations

import os
from collections.abc import Sequence


class SentenceTransformerEmbeddings:
    def __init__(self, model_name: str) -> None:
        # Keep the desktop UI responsive while the local model initializes.
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("OMP_NUM_THREADS", "2")
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required for dense retrieval. Run pip install -r requirements.txt."
            ) from exc
        self.model_name = model_name
        self._model = SentenceTransformer(model_name)
        try:
            import torch

            torch.set_num_threads(2)
        except (ImportError, RuntimeError):
            pass

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts), batch_size=32, show_progress_bar=False, normalize_embeddings=True
        )
        return vectors.tolist()

    def embed_query(self, query: str) -> list[float]:
        return self._model.encode(query, normalize_embeddings=True).tolist()
