import json
from pathlib import Path
from typing import ClassVar

from finsight.schemas import DocumentChunk, RetrievalHit


def make_hit(page: int, text: str = "child evidence", parent_text: str = "", **fields) -> RetrievalHit:
    chunk = DocumentChunk(
        chunk_id=fields.pop("chunk_id", f"page_{page}_chunk_1"),
        text=text,
        parent_text=parent_text,
        company="Apple Inc.",
        ticker="AAPL",
        fiscal_year=2025,
        fiscal_quarter="Q1",
        page_number=page,
        chunk_index=1,
        parent_id=f"page_{page}",
    )
    return RetrievalHit(chunk, 1.0)


def write_report(path: Path, company: str, ticker: str, pages: list[str]) -> Path:
    metadata = {
        "company": company,
        "ticker": ticker,
        "fiscal_year": 2025,
        "fiscal_quarter": "Q1",
        "file_name": f"{path.stem}.pdf",
    }
    payload = {
        "report_metadata": metadata,
        "pages": [
            {**metadata, "page_number": number, "text": text}
            for number, text in enumerate(pages, 1)
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class FakeGenerator:
    """Stands in for the paid Groq call and records what it was asked."""

    calls: ClassVar[list[tuple[str, str]]] = []

    def __init__(self, api_key: str, model: str) -> None:
        self.model = model

    def generate(self, question: str, context: str) -> str:
        type(self).calls.append((question, context))
        return f"answer {len(type(self).calls)}"
