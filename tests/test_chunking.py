import unittest
from itertools import pairwise

from finsight.chunking import chunk_report, recursive_split


class ChunkingTests(unittest.TestCase):
    def test_recursive_split_respects_size_and_overlap(self):
        text = ("Revenue increased during the quarter. " * 80).strip()
        chunks = recursive_split(text, chunk_size=180, chunk_overlap=30)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(0 < len(chunk) <= 180 for chunk in chunks))

    def test_recursive_split_rejects_invalid_overlap(self):
        with self.assertRaises(ValueError):
            recursive_split("abc", chunk_size=100, chunk_overlap=100)

    def test_overlap_does_not_create_fragments(self):
        text = ("Revenue increased during the quarter. " * 80).strip()
        chunks = recursive_split(text, chunk_size=180, chunk_overlap=30)
        self.assertGreaterEqual(min(len(chunk) for chunk in chunks[:-1]), 90)

    def test_overlap_repeats_whole_words_from_the_previous_chunk(self):
        text = "\n".join(f"Item{row} {row}4,300 {row}9,575" for row in range(10, 60))
        chunks = recursive_split(text, chunk_size=200, chunk_overlap=40)
        source_tokens = set(text.split())
        for previous, current in pairwise(chunks):
            self.assertLessEqual(set(current.split()), source_tokens)
            self.assertIn(current.split()[0], previous.split())

    def test_short_heading_stays_with_the_text_that_follows_it(self):
        text = "Net sales\n\n" + "\n".join(f"Row {row} 124,300" for row in range(60))
        chunks = recursive_split(text, chunk_size=200, chunk_overlap=0)
        self.assertTrue(chunks[0].startswith("Net sales"))
        self.assertIn("Row 0 124,300", chunks[0])

    def test_split_keeps_every_line(self):
        lines = [f"Row {row} 124,300" for row in range(60)]
        joined = "\n".join(recursive_split("\n".join(lines), chunk_size=200, chunk_overlap=40))
        self.assertEqual([line for line in lines if line not in joined], [])

    def test_chunk_report_preserves_parent_page(self):
        report = {
            "report_metadata": {"company": "Example", "ticker": "EX", "fiscal_year": 2025},
            "pages": [
                {
                    "company": "Example",
                    "ticker": "EX",
                    "fiscal_year": 2025,
                    "fiscal_quarter": "Q1",
                    "page_number": 7,
                    "text": "Total revenue was 100. " * 50,
                }
            ],
        }
        chunks = chunk_report(report, chunk_size=120, chunk_overlap=20)
        self.assertTrue(all(chunk.parent_id == "ex_fy2025_q1_page_7" for chunk in chunks))
        self.assertTrue(all(chunk.parent_text == report["pages"][0]["text"] for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
