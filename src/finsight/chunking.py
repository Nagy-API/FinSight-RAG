from __future__ import annotations

import re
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
        if buffer:
            segments.append(buffer.strip())
        if len(part) > chunk_size:
            segments.extend(_recursive_segments(part, chunk_size, rest))
            buffer = ""
        else:
            buffer = part
    if buffer.strip():
        segments.append(buffer.strip())
    return segments


def recursive_split(text: str, chunk_size: int = 900, chunk_overlap: int = 120) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be non-negative and smaller than chunk_size")

    base = _recursive_segments(text, chunk_size, SEPARATORS)
    if not base or chunk_overlap == 0:
        return base

    chunks = [base[0]]
    for segment in base[1:]:
        previous_tail = chunks[-1][-chunk_overlap:].lstrip()
        available = chunk_size - len(previous_tail) - 1
        if available <= 0:
            chunks.append(segment[:chunk_size])
            continue
        combined = f"{previous_tail} {segment[:available]}".strip()
        chunks.append(combined)
        remainder = segment[available:].strip()
        if remainder:
            chunks.extend(_recursive_segments(remainder, chunk_size, SEPARATORS))
    return [chunk for chunk in chunks if chunk]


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

