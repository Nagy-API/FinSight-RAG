import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import FakeGenerator, write_report

from finsight.config import Settings
from finsight.evaluation import answer_for_evaluation
from finsight.pipeline import FinSightRAG

APPLE_PAGE = "Apple net sales were 124,300 million. " + "Products and services detail. " * 60
META_PAGE = "Meta revenue was 48,385 million. " + "Advertising revenue detail. " * 60


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "processed").mkdir()
        write_report(root / "processed" / "aapl.json", "Apple Inc.", "AAPL", [APPLE_PAGE])
        write_report(root / "processed" / "meta.json", "Meta Platforms, Inc.", "META", [META_PAGE])
        self.rag = FinSightRAG(
            Settings(
                processed_dir=root / "processed",
                raw_reports_dir=root / "raw",
                chroma_dir=root / "chroma",
            ),
            enable_dense=False,
        )
        FakeGenerator.calls = []
        patcher = patch("finsight.pipeline.GroqGenerator", FakeGenerator)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_arabic_question_finds_the_named_company(self):
        hits, _ = self.rag.retrieve("كم بلغت مبيعات أبل؟", mode="sparse")
        self.assertEqual({hit.chunk.ticker for hit in hits}, {"AAPL"})

    def test_original_question_is_sent_to_the_model(self):
        self.rag.ask("كم بلغت مبيعات أبل؟", mode="sparse")
        self.assertEqual(FakeGenerator.calls[0][0], "كم بلغت مبيعات أبل؟")

    def test_reported_sources_are_the_ones_sent_to_the_model(self):
        result = self.rag.ask("Compare Apple net sales with Meta revenue", mode="sparse")
        context = FakeGenerator.calls[0][1]
        self.assertEqual(len(result.sources), context.count("[S"))
        self.assertTrue(all(source.text in context for source in result.sources))

    def test_evaluation_scores_the_pages_the_model_saw(self):
        _, contexts = answer_for_evaluation(self.rag, "Apple net sales", "sparse", {})
        self.assertEqual(len(contexts), 1)
        self.assertIn(APPLE_PAGE.strip(), contexts[0])

    def test_evaluation_reuses_an_answer_for_the_same_evidence(self):
        cache = {}
        first = answer_for_evaluation(self.rag, "Apple net sales", "sparse", cache)
        self.assertEqual(answer_for_evaluation(self.rag, "Apple net sales", "sparse", cache), first)
        self.assertEqual(len(FakeGenerator.calls), 1)

    def test_evaluation_asks_again_when_the_evidence_changes(self):
        cache = {}
        answer_for_evaluation(self.rag, "Apple net sales", "sparse", cache)
        self.rag.settings.max_context_characters = 1_000
        answer_for_evaluation(self.rag, "Apple net sales", "sparse", cache)
        self.assertEqual(len(FakeGenerator.calls), 2)


if __name__ == "__main__":
    unittest.main()
