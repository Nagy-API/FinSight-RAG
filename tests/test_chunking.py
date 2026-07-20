import unittest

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
