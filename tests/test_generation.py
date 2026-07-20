import unittest

from finsight.generation import SYSTEM_PROMPT, build_context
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


if __name__ == "__main__":
    unittest.main()
