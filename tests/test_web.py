import json
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from helpers import write_report
from starlette.testclient import TestClient

from finsight.config import Settings
from finsight.pipeline import FinSightRAG
from finsight.web import create_app


class StubGenerator:
    calls = 0
    reply = "Net income was $20,838 million [S1]."

    def __init__(self, *args, **kwargs):
        pass

    def generate(self, question, context):
        type(self).calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


class WebTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name in ("processed", "raw", "site"):
            (root / name).mkdir()
        write_report(root / "processed" / "a.json", "Apple Inc.", "AAPL",
                     ["Net income 20,838 for the quarter", "Cash and equivalents 30,299"])
        write_report(root / "processed" / "m.json", "Meta Platforms, Inc.", "META",
                     ["Net income 9,999 for the quarter"])
        (root / "site" / "index.html").write_text("<h1>Fin</h1>", encoding="utf-8")
        page_words = {
            "AAPL-1": [[0, 0, 9, 9, "Net"], [10, 0, 19, 9, "income"], [20, 0, 29, 9, "20,838"]],
            "AAPL-2": [],
            "META-1": [],
        }
        settings = Settings(processed_dir=root / "processed", raw_reports_dir=root / "raw",
                            chroma_dir=root / "chroma")
        self.loads = 0

        def load():
            self.loads += 1
            return FinSightRAG(settings, enable_dense=False)

        class Generator(StubGenerator):
            pass

        self.generator = Generator
        patcher = patch("finsight.web.GroqGenerator", Generator)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(create_app(load, page_words, root / "site", limit=3))

    def ask(self, question, **headers):
        return self.client.post("/api/ask", json={"question": question}, headers=headers)

    def lines(self, question, **headers):
        response = self.ask(question, **headers)
        self.assertEqual(response.status_code, 200)
        return [json.loads(line) for line in response.text.splitlines()]

    def test_pages_arrive_before_the_answer(self):
        pages, answer = self.lines("What was Apple's net income?")
        self.assertEqual(pages["type"], "pages")
        self.assertEqual(pages["tickers"], ["AAPL"])
        self.assertEqual(pages["sources"][0]["key"], "AAPL-1")
        self.assertEqual(pages["order"]["merged"][0], "AAPL-1")
        self.assertCountEqual(pages["order"]["merged"], ["AAPL-1", "AAPL-2"])
        self.assertEqual(answer["type"], "answer")
        self.assertEqual(answer["figures"][0]["at"]["rect"], [20, 0, 29, 9])
        self.assertEqual(answer["cited"], [0])

    def test_question_without_a_company_searches_every_report(self):
        pages, _ = self.lines("What was net income?")
        self.assertEqual(pages["tickers"], ["AAPL", "META"])

    def test_company_outside_the_corpus_gets_a_refusal_without_a_paid_call(self):
        pages, answer = self.lines("What was Microsoft's net income?")
        self.assertEqual(pages["sources"], [])
        self.assertEqual(answer["cited"], [])
        self.assertIn("do not contain", answer["blocks"][0][0])
        self.assertEqual(self.generator.calls, 0)

    def test_refusal_is_in_the_language_of_the_question(self):
        _, answer = self.lines("كام صافي دخل مايكروسوفت؟")
        self.assertEqual(answer["lang"], "ar")
        self.assertIn("التقارير", answer["blocks"][0][0])

    def test_repeated_question_is_answered_from_memory(self):
        first = self.lines("What was Apple's net income?")
        self.assertEqual(self.lines("  what was apple's  net income? "), first)
        self.assertEqual(self.generator.calls, 1)
        self.assertEqual(self.loads, 1)

    def test_bad_questions_are_rejected(self):
        for body in ({"question": "  "}, {"question": "x" * 301}, {"question": 5}, {}, []):
            with self.subTest(str(body)[:30]):
                self.assertEqual(self.client.post("/api/ask", json=body).status_code, 400)
        self.assertEqual(self.client.post("/api/ask", content=b"{").status_code, 400)

    def test_visitor_limit_counts_each_visitor_separately(self):
        for number in range(3):
            self.lines(f"Apple net income {number}", **{"x-real-ip": "1.1.1.1"})
        blocked = self.ask("Apple net income 4", **{"x-real-ip": "1.1.1.1"})
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()["reason"], "limit")
        self.assertGreater(int(blocked.headers["retry-after"]), 0)
        self.assertEqual(self.ask("Apple net income 5", **{"x-real-ip": "2.2.2.2"}).status_code, 200)

    def test_busy_model_is_reported_and_not_remembered(self):
        import groq
        import httpx

        response = httpx.Response(429, request=httpx.Request("POST", "https://example.test"))
        self.generator.reply = groq.RateLimitError("secret detail", response=response, body=None)
        response = self.ask("Apple net income")
        self.assertNotIn("secret detail", response.text)
        self.assertEqual(json.loads(response.text.splitlines()[-1]), {"type": "error", "reason": "busy"})
        self.generator.reply = StubGenerator.reply
        self.assertEqual(self.lines("Apple net income")[-1]["type"], "answer")

    def test_unexpected_failure_hides_its_details(self):
        self.generator.reply = RuntimeError("secret detail")
        with self.assertLogs("finsight.web", "ERROR"):
            response = self.ask("Apple net income")
        self.assertNotIn("secret detail", response.text)
        self.assertEqual(json.loads(response.text.splitlines()[-1])["reason"], "down")

    def test_site_opens_without_loading_the_search(self):
        self.assertIn("Fin", self.client.get("/").text)
        self.assertEqual(self.loads, 0)
        self.assertEqual(self.client.get("/api/ready").json(), {"ready": True})
        self.assertEqual(self.loads, 1)

    def test_host_can_serve_the_site_files_itself(self):
        client = TestClient(create_app(lambda: None, {}))
        self.assertEqual(client.post("/api/ask", json={}).status_code, 400)
        self.assertEqual(client.get("/").status_code, 404)

    def test_visitors_arriving_together_share_one_warm_up(self):
        # The first search downloads the model, and two downloads at once corrupt the file.
        running, most, total = 0, 0, 0
        search = FinSightRAG._dense_search

        def slow_search(rag, query, k):
            nonlocal running, most, total
            if query == "warm up":
                total += 1
                running += 1
                most = max(most, running)
                time.sleep(0.05)
                running -= 1
            else:
                self.assertEqual((running, total), (0, 1))
            return search(rag, query, k)

        with patch.object(FinSightRAG, "_dense_search", slow_search), ThreadPoolExecutor(3) as pool:
            replies = list(pool.map(self.ask, ["Apple cash", "Apple income", "Meta income"]))
        self.assertTrue(all('"type": "answer"' in reply.text for reply in replies))
        self.assertEqual((self.loads, most, total), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
