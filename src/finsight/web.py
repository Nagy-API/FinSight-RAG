"""The public FinSight site: static pages plus one endpoint that answers questions."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable, Iterator
from pathlib import Path

import groq
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .config import PROJECT_ROOT
from .figures import Word, read_answer
from .generation import GroqGenerator, build_sources, join_sources
from .pipeline import FinSightRAG
from .query_language import to_search_query
from .retrieval import infer_company_tickers
from .schemas import RetrievalHit

logger = logging.getLogger(__name__)

MAX_QUESTION = 300
WINDOW_SECONDS = 600
REMEMBERED_ANSWERS = 200
STYLE = (
    "Answer in at most four short sentences or bullet points. "
    "Do not use tables, headings, or formulas."
)
NO_EVIDENCE = {
    "en": "The supplied reports do not contain enough information to answer this question.",
    "ar": "التقارير الموجودة لا تحتوي على معلومات كافية للإجابة عن هذا السؤال.",
}


def _language(text: str) -> str:
    return "ar" if re.search(r"[\u0600-\u06ff]", text) else "en"


def _page_key(hit: RetrievalHit) -> str:
    return f"{hit.chunk.ticker}-{hit.chunk.page_number}"


def _page_order(hits: list[RetrievalHit], tickers: set[str]) -> list[str]:
    return list(dict.fromkeys(_page_key(hit) for hit in hits if hit.chunk.ticker in tickers))


class VisitorLimit:
    """Count recent questions per visitor, in the memory of this server only."""

    def __init__(self, limit: int, window: float = WINDOW_SECONDS) -> None:
        self.limit = limit
        self.window = window
        self.recent: dict[str, deque[float]] = {}
        self.lock = threading.Lock()

    def wait_seconds(self, visitor: str) -> int:
        """Record a question and return 0, or return how long the visitor must wait."""
        now = time.monotonic()
        with self.lock:
            for name in [name for name, times in self.recent.items() if times[-1] <= now - self.window]:
                del self.recent[name]
            times = self.recent.setdefault(visitor, deque())
            while times and times[0] <= now - self.window:
                times.popleft()
            if len(times) >= self.limit:
                return int(times[0] + self.window - now) + 1
            times.append(now)
            return 0


class Assistant:
    """Answer questions as a stream of events: the pages first, then the answer."""

    def __init__(self, load: Callable[[], FinSightRAG], page_words: dict[str, list[Word]]) -> None:
        self._load = load
        self._rag: FinSightRAG | None = None
        self._lock = threading.Lock()
        self._memory: OrderedDict[str, list[dict]] = OrderedDict()
        self.page_words = page_words

    @property
    def rag(self) -> FinSightRAG:
        with self._lock:
            if self._rag is None:
                # Warm up behind the lock: visitors who arrive together must not each
                # download the model to the same file.
                rag = self._load()
                rag.warm_up()
                self._rag = rag
            return self._rag

    def events(self, question: str) -> Iterator[dict]:
        name = " ".join(question.lower().split())
        if name in self._memory:
            yield from self._memory[name]
            return
        events = []
        for event in self._answer(question):
            events.append(event)
            yield event
        self._memory[name] = events
        while len(self._memory) > REMEMBERED_ANSWERS:
            self._memory.popitem(last=False)

    def _answer(self, question: str) -> Iterator[dict]:
        rag = self.rag
        query = to_search_query(question)
        hits, _ = rag.retrieve(question)
        sources = build_sources(hits, rag.settings.max_context_characters)
        corpus = {chunk.ticker for chunk in rag.chunks}
        tickers = (infer_company_tickers(query, rag.chunks) & corpus) or corpus

        everything = len(rag.chunks)
        by_words = _page_order(rag.sparse.search(query, everything), tickers)
        by_meaning = _page_order(rag._dense_search(query, everything), tickers)
        pages = sorted(
            {(chunk.ticker, chunk.page_number) for chunk in rag.chunks if chunk.ticker in tickers}
        )
        keys = [f"{ticker}-{page}" for ticker, page in pages]

        def rank(key: str) -> int:
            return sum(
                order.index(key) if key in order else len(keys) for order in (by_words, by_meaning)
            )

        used = [_page_key(source.hit) for source in sources]
        yield {
            "type": "pages",
            "tickers": sorted(tickers),
            "sources": [
                {
                    "key": _page_key(source.hit),
                    "page": source.hit.chunk.page_number,
                    "ticker": source.hit.chunk.ticker,
                    "url": source.hit.chunk.source_url,
                }
                for source in sources
            ],
            "order": {
                "words": list(dict.fromkeys(by_words + keys)),
                "meaning": list(dict.fromkeys(by_meaning + keys)),
                "merged": list(dict.fromkeys(used + sorted(keys, key=rank))),
            },
        }

        if sources:
            settings = rag.settings
            generator = GroqGenerator(settings.groq_api_key or "", settings.groq_model, style=STYLE)
            text = generator.generate(question, join_sources(sources))
        else:
            text = NO_EVIDENCE[_language(question)]
        yield {
            "type": "answer",
            "lang": _language(text),
            **read_answer(text, [self.page_words.get(key, []) for key in used], query),
        }


def create_app(
    load: Callable[[], FinSightRAG],
    page_words: dict[str, list[Word]],
    site: Path | None = None,
    *,
    limit: int = 12,
) -> Starlette:
    assistant = Assistant(load, page_words)
    visitors = VisitorLimit(limit)

    def stream(question: str) -> Iterator[str]:
        try:
            for event in assistant.events(question):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except groq.RateLimitError:
            yield json.dumps({"type": "error", "reason": "busy"}) + "\n"
        except Exception:
            # The visitor only learns that it failed; the details stay in the log.
            logger.exception("Could not answer a question")
            yield json.dumps({"type": "error", "reason": "down"}) + "\n"

    async def ask(request: Request) -> Response:
        try:
            question = (await request.json())["question"].strip()
        except (ValueError, KeyError, TypeError, AttributeError):
            question = ""
        if not question or len(question) > MAX_QUESTION:
            return JSONResponse({"reason": "question"}, status_code=400)
        visitor = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
        wait = visitors.wait_seconds(visitor)
        if wait:
            return JSONResponse(
                {"reason": "limit"}, status_code=429, headers={"Retry-After": str(wait)}
            )
        return StreamingResponse(
            stream(question),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    async def ready(_: Request) -> Response:
        await run_in_threadpool(lambda: assistant.rag)
        return JSONResponse({"ready": True}, headers={"Cache-Control": "no-store"})

    routes = [Route("/api/ask", ask, methods=["POST"]), Route("/api/ready", ready)]
    if site:
        routes.append(Mount("/", StaticFiles(directory=site, html=True)))
    return Starlette(routes=routes)


def site_app() -> Starlette:
    """Serve the site in this repository: uvicorn --factory finsight.web:site_app"""
    words = json.loads((PROJECT_ROOT / "data" / "page_words.json").read_text(encoding="utf-8"))
    return create_app(FinSightRAG, words, PROJECT_ROOT / "web")
