import unittest

from helpers import make_hit

from finsight.generation import SYSTEM_PROMPT, build_context, build_sources
from finsight.schemas import DocumentChunk, RetrievalHit


class GenerationTests(unittest.TestCase):
    def test_prompt_requires_grounding_and_citations(self):
        self.assertIn("ONLY", SYSTEM_PROMPT)
        self.assertIn("[S1]", SYSTEM_PROMPT)

    def test_context_expands_child_to_parent_and_deduplicates(self):
        chunk = DocumentChunk(
            chunk_id="c1",
            text="small child",
            parent_text="complete parent page",
            company="Apple",
            ticker="AAPL",
            fiscal_year=2025,
            fiscal_quarter="Q1",
            page_number=1,
            chunk_index=1,
            parent_id="p1",
        )
        context = build_context([RetrievalHit(chunk, 1), RetrievalHit(chunk, .5)])
        self.assertEqual(context.count("complete parent page"), 1)
        self.assertIn("[S1]", context)

    def test_page_that_does_not_fit_is_replaced_by_its_matching_chunks(self):
        hits = [
            make_hit(1, parent_text="a" * 600),
            make_hit(2, "first match", "b" * 600, chunk_id="2-1"),
            make_hit(2, "second match", "b" * 600, chunk_id="2-2"),
        ]
        context = build_context(hits, max_characters=1_000)
        self.assertIn("a" * 600, context)
        self.assertNotIn("bbb", context)
        self.assertIn("first match", context)
        self.assertIn("second match", context)

    def test_context_never_exceeds_the_budget(self):
        hits = [make_hit(page, parent_text="x" * 300) for page in range(1, 9)]
        self.assertLessEqual(len(build_context(hits, max_characters=1_000)), 1_000)

    def test_sources_match_the_context_labels(self):
        hits = [make_hit(page, "y" * 200, "x" * 400) for page in range(1, 9)]
        sources = build_sources(hits, max_characters=1_000)
        self.assertLess(len(sources), len(hits))
        for number, source in enumerate(sources, 1):
            self.assertTrue(source.text.startswith(f"[S{number}] "))
            self.assertIn(f"page {source.hit.chunk.page_number}", source.text)


if __name__ == "__main__":
    unittest.main()
