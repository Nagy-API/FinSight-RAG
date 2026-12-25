import unittest
from unittest.mock import patch

from helpers import make_hit

from finsight.generation import SYSTEM_PROMPT, GroqGenerator, build_context, build_sources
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


class GroqRequestTests(unittest.TestCase):
    def generate(self, model: str, reply: str = "answer") -> tuple[str, dict]:
        with patch("groq.Groq") as client:
            create = client.return_value.chat.completions.create
            create.return_value.choices[0].message.content = reply
            answer = GroqGenerator("test", model).generate("question", "context")
        return answer, create.call_args.kwargs

    def test_reasoning_model_keeps_room_for_the_answer(self):
        _, request = self.generate("openai/gpt-oss-120b")
        self.assertEqual(request["reasoning_effort"], "low")
        self.assertGreaterEqual(request["max_tokens"], 2_000)

    def test_citations_use_the_labels_shown_in_the_interface(self):
        answer, _ = self.generate("openai/gpt-oss-120b", "Sales rose【S1】【S2】.")
        self.assertEqual(answer, "Sales rose [S1] [S2].")

    def test_uneven_citations_are_tidied(self):
        for reply in ("Sales rose [ S1 ].", "Sales rose [\u200bS1].", "Sales rose【S1†L3-L5】."):
            with self.subTest(reply):
                self.assertEqual(self.generate("openai/gpt-oss-120b", reply)[0], "Sales rose [S1].")
        answer, _ = self.generate("openai/gpt-oss-120b", "Sales rose [S1, S2].\n\nNew [S3]")
        self.assertEqual(answer, "Sales rose [S1] [S2].\n\nNew [S3]")

    def test_style_is_added_to_the_grounding_rules(self):
        with patch("groq.Groq") as client:
            create = client.return_value.chat.completions.create
            create.return_value.choices[0].message.content = "answer"
            GroqGenerator("test", "model", style="Be brief.").generate("question", "context")
        system = create.call_args.kwargs["messages"][0]["content"]
        self.assertTrue(system.startswith(SYSTEM_PROMPT))
        self.assertTrue(system.endswith("Be brief."))

    def test_other_models_do_not_get_the_reasoning_option(self):
        _, request = self.generate("another/model")
        self.assertNotIn("reasoning_effort", request)


if __name__ == "__main__":
    unittest.main()
