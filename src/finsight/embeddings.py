from __future__ import annotations

import importlib.util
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


class OnnxMiniLMEmbeddings:
    """The same MiniLM model through ONNX, for hosts where PyTorch is too large."""

    def __init__(self, model_name: str) -> None:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        self.model_name = model_name
        self._model = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model(list(texts))]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_documents([query])[0]


def sentence_transformers_available() -> bool:
    return importlib.util.find_spec("sentence_transformers") is not None


def load_embeddings(model_name: str) -> SentenceTransformerEmbeddings | OnnxMiniLMEmbeddings:
    if model_name.endswith("/all-MiniLM-L6-v2") and not sentence_transformers_available():
        return OnnxMiniLMEmbeddings(model_name)
    return SentenceTransformerEmbeddings(model_name)
