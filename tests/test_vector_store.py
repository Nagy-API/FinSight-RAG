import tempfile
import unittest

from helpers import make_hit

from finsight.vector_store import ChromaVectorStore


class StubEmbeddings:
    def __init__(self, model_name: str, vector: list[float]) -> None:
        self.model_name = model_name
        self.vector = vector

    def embed_documents(self, texts):
        return [self.vector for _ in texts]

    def embed_query(self, query):
        return self.vector


class EmbeddingModelChangeTests(unittest.TestCase):
    def setUp(self):
        # Chroma keeps its SQLite file open, which blocks deletion on Windows.
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.path = temporary.name
        self.chunks = [make_hit(page).chunk for page in (1, 2)]

    def sync(self, model_name: str, vector: list[float]) -> int:
        store = ChromaVectorStore(self.path, "reports", StubEmbeddings(model_name, vector))
        embedded = store.sync(self.chunks)
        by_id = {chunk.chunk_id: chunk for chunk in self.chunks}
        self.assertEqual(len(store.search("question", by_id, 5)), 2)
        return embedded

    def test_unchanged_model_reuses_the_index(self):
        self.assertEqual(self.sync("model-a", [1.0, 0.0]), 2)
        self.assertEqual(self.sync("model-a", [1.0, 0.0]), 0)

    def test_new_model_rebuilds_the_index(self):
        self.sync("model-a", [1.0, 0.0])
        self.assertEqual(self.sync("model-b", [0.0, 1.0]), 2)

    def test_new_model_may_use_a_different_vector_size(self):
        self.sync("model-a", [1.0, 0.0])
        self.assertEqual(self.sync("model-c", [1.0, 0.0, 0.0]), 2)


if __name__ == "__main__":
    unittest.main()
