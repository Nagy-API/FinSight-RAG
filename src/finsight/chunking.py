from __future__ import annotations

import re
from itertools import pairwise
from typing import Any

from .schemas import DocumentChunk


SEPARATORS = ("\n\n", "\n", ". ", "; ", ", ", " ")


def _recursive_segments(text: str, chunk_size: int, separators: tuple[str, ...]) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]
    if not separators:
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    separator, rest = separators[0], separators[1:]
    parts = text.split(separator)
    if len(parts) == 1:
        return _recursive_segments(text, chunk_size, rest)

    segments: list[str] = []
    buffer = ""
    for part in parts:
        candidate = part if not buffer else buffer + separator + part
        if len(candidate) <= chunk_size:
            buffer = candidate
            continue
        if len(part) > chunk_size:
            # Split the pending text together with the oversized part, and keep the
            # last piece open, so headings and short rows never become tiny chunks.
            *complete, buffer = _recursive_segments(candidate, chunk_size, rest) or [""]
            segments.extend(complete)
            continue
        if buffer.strip():
            segments.append(buffer.strip())
        buffer = part
    if buffer.strip():
        segments.append(buffer.strip())
    return segments


def _overlap_tail(text: str, size: int) -> str:
    """Return the end of ``text`` without starting inside a word or a number."""
    if size <= 0:
        return ""
    if len(text) <= size:
        return text
    tail = text[-size:]
    if not text[-size - 1].isspace():
        boundary = re.search(r"\s", tail)
        tail = tail[boundary.end() :] if boundary else ""
    return tail.strip()


def recursive_split(text: str, chunk_size: int = 900, chunk_overlap: int = 120) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be non-negative and smaller than chunk_size")

    if chunk_overlap == 0 or len(text.strip()) <= chunk_size:
        return _recursive_segments(text, chunk_size, SEPARATORS)

    # Reserve room for the overlap up front so adding it never pushes text out.
    segments = _recursive_segments(text, max(1, chunk_size - chunk_overlap - 1), SEPARATORS)
    chunks = segments[:1]
    for previous, segment in pairwise(segments):
        tail = _overlap_tail(previous, min(chunk_overlap, chunk_size - len(segment) - 1))
        chunks.append(f"{tail}\n{segment}" if tail else segment)
    return chunks


def chunk_report(
    report: dict[str, Any], chunk_size: int = 900, chunk_overlap: int = 120
) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    report_meta = report.get("report_metadata", {})
    for page in report["pages"]:
        ticker = str(page.get("ticker") or report_meta.get("ticker", "UNKNOWN")).upper()
        fiscal_year = int(page.get("fiscal_year") or report_meta.get("fiscal_year", 0))
        fiscal_quarter = str(
            page.get("fiscal_quarter") or report_meta.get("fiscal_quarter", "NA")
        ).upper()
        page_number = int(page["page_number"])
        parent_id = f"{ticker.lower()}_fy{fiscal_year}_{fiscal_quarter.lower()}_page_{page_number}"
        for index, text in enumerate(
            recursive_split(page["text"], chunk_size=chunk_size, chunk_overlap=chunk_overlap), 1
        ):
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{parent_id}_chunk_{index}",
                    text=text,
                    parent_id=parent_id,
                    parent_text=page["text"],
                    company=str(page.get("company") or report_meta.get("company", "Unknown")),
                    ticker=ticker,
                    fiscal_year=fiscal_year,
                    fiscal_quarter=fiscal_quarter,
                    page_number=page_number,
                    chunk_index=index,
                    period_end_date=str(page.get("period_end_date", "")),
                    document_type=str(page.get("document_type", "Quarterly financial report")),
                    source_url=str(page.get("source_url", "")),
                    file_name=str(page.get("file_name") or report_meta.get("file_name", "")),
                )
            )
    return chunks


def normalize_query_terms(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9]+(?:\.[0-9]+)?", text.lower())

