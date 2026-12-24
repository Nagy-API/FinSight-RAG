import json
import os
import tempfile
import unittest
from pathlib import Path

import fitz
from helpers import write_report

from finsight.corpus import load_corpus
from finsight.ingestion import ingest_pdf


class ReportReplacementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def test_newest_file_replaces_an_older_copy_of_the_same_report(self):
        old = write_report(self.directory / "apple.json", "Apple Inc.", "AAPL", ["old one", "old two"])
        new = write_report(self.directory / "aapl.json", "Apple Inc.", "AAPL", ["new one"])
        os.utime(old, (1_000, 1_000))
        os.utime(new, (2_000, 2_000))
        self.assertEqual([chunk.text for chunk in load_corpus(self.directory)], ["new one"])

    def test_different_reports_are_all_loaded(self):
        write_report(self.directory / "apple.json", "Apple Inc.", "AAPL", ["apple"])
        write_report(self.directory / "meta.json", "Meta Platforms, Inc.", "META", ["meta"])
        self.assertEqual({chunk.ticker for chunk in load_corpus(self.directory)}, {"AAPL", "META"})

    def test_reingesting_updates_the_existing_file_for_that_report(self):
        existing = write_report(self.directory / "apple.json", "Apple Inc.", "AAPL", ["old text"])
        pdf_path = self.directory / "report.pdf"
        with fitz.open() as document:
            document.new_page().insert_text((72, 72), "fresh text")
            document.save(pdf_path)

        output = ingest_pdf(
            pdf_path,
            self.directory,
            company="Apple Inc.",
            ticker="aapl",
            fiscal_year=2025,
            fiscal_quarter="q1",
        )

        self.assertEqual(output, existing)
        self.assertEqual(len(list(self.directory.glob("*.json"))), 1)
        self.assertIn("fresh text", json.loads(output.read_text(encoding="utf-8"))["pages"][0]["text"])


if __name__ == "__main__":
    unittest.main()
