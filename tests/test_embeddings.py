import unittest
from unittest.mock import patch

from finsight import embeddings

MINILM = "sentence-transformers/all-MiniLM-L6-v2"


class EmbeddingBackendTests(unittest.TestCase):
    def load(self, model_name: str, *, installed: bool) -> str:
        with (
            patch.object(embeddings, "sentence_transformers_available", return_value=installed),
            patch.object(embeddings, "SentenceTransformerEmbeddings", return_value="torch"),
            patch.object(embeddings, "OnnxMiniLMEmbeddings", return_value="onnx"),
        ):
            return embeddings.load_embeddings(model_name)

    def test_full_install_uses_sentence_transformers(self):
        self.assertEqual(self.load(MINILM, installed=True), "torch")

    def test_light_install_runs_minilm_with_onnx(self):
        self.assertEqual(self.load(MINILM, installed=False), "onnx")

    def test_light_install_does_not_swap_another_model_for_minilm(self):
        self.assertEqual(self.load("BAAI/bge-small-en-v1.5", installed=False), "torch")


if __name__ == "__main__":
    unittest.main()
