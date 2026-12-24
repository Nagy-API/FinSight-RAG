import os
import unittest
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from helpers import make_hit
from streamlit.testing.v1 import AppTest

from finsight.generation import build_sources
from finsight.schemas import RAGAnswer

APP_PATH = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


class FakeRAG:
    def __init__(self, *args, **kwargs) -> None:
        pass

    def ask(self, question, **kwargs):
        hits = [make_hit(1, "Sales $124 and $119"), make_hit(2, "Not sent to the model")]
        return RAGAnswer(
            question=question,
            answer="Net income was $36 versus $33 [S1].",
            hits=hits,
            sources=build_sources(hits[:1]),
            query_variants=[question],
            model="test-model",
            diagnostics={"latency_seconds": 0.1, "retrieval_mode": "hybrid"},
        )


class AppTests(unittest.TestCase):
    def setUp(self):
        for patcher in (
            patch.dict(os.environ, {"GROQ_API_KEY": "test"}),
            patch("finsight.pipeline.FinSightRAG", FakeRAG),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        self.app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.app.chat_input[0].set_value("How did it change?").run()

    def assert_answer_is_readable(self):
        self.assertEqual(len(self.app.exception), 0)
        rendered = [element.value for element in self.app.markdown]
        self.assertIn(r"Net income was \$36 versus \$33 [S1].", rendered)
        expanders = [expander.label for expander in self.app.expander]
        self.assertEqual(expanders, ["Sources and evidence · 1"])

    def test_answer_shows_dollars_and_only_the_sources_used(self):
        self.assert_answer_is_readable()
        self.assertIn(r"Sales \$124 and \$119", [caption.value for caption in self.app.caption])

    def test_reports_can_be_uploaded_locally(self):
        self.assertIn("Process report", [button.label for button in self.app.button])

    def test_read_only_site_does_not_accept_uploads(self):
        with patch.dict(os.environ, {"FINSIGHT_READ_ONLY": "1"}):
            self.app.run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertNotIn("Process report", [button.label for button in self.app.button])

    def test_answer_stays_the_same_in_the_chat_history(self):
        self.app.run()
        self.assert_answer_is_readable()


if __name__ == "__main__":
    unittest.main()
