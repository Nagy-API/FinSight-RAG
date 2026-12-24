from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class DocumentChunk:
    chunk_id: str
    text: str
    company: str
    ticker: str
    fiscal_year: int
    fiscal_quarter: str
    page_number: int
    chunk_index: int
    parent_id: str
    parent_text: str = ""
    period_end_date: str = ""
    document_type: str = "Quarterly financial report"
    source_url: str = ""
    file_name: str = ""

    def metadata(self) -> dict[str, str | int]:
        return {
            key: value
            for key, value in asdict(self).items()
            if key not in {"text", "parent_text"} and value not in (None, "")
        }


@dataclass(slots=True)
class RetrievalHit:
    chunk: DocumentChunk
    score: float
    rank: int = 0
    retrievers: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ContextSource:
    """One labelled source, exactly as it was sent to the model."""

    hit: RetrievalHit
    text: str


@dataclass(slots=True)
class RAGAnswer:
    question: str
    answer: str
    hits: list[RetrievalHit]
    sources: list[ContextSource]
    query_variants: list[str]
    model: str
    diagnostics: dict[str, Any] = field(default_factory=dict)

