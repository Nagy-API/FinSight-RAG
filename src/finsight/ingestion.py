from __future__ import annotations

import json
import re
import shutil
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def _clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u2019", "'").replace("\u2014", "—")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _table_to_markdown(table: list[list[Any]]) -> str:
    rows = [["" if cell is None else _clean_text(str(cell)) for cell in row] for row in table]
    if not rows or not any(any(cell for cell in row) for row in rows):
        return ""
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    header = rows[0]
    body = rows[1:]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in body)
    return "\n".join(lines)


def parse_pdf(pdf_path: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    """Extract ordered page text plus detected tables while preserving source metadata."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required. Install the project dependencies first.") from exc

    document = fitz.open(pdf_path)
    if document.is_encrypted:
        raise ValueError(f"Encrypted PDFs are not supported: {pdf_path.name}")

    pages: list[dict[str, Any]] = []
    for page_index, page in enumerate(document):
        blocks = page.get_text("blocks", sort=True)
        text = _clean_text("\n".join(str(block[4]) for block in blocks if len(block) > 4))
        tables: list[str] = []
        try:
            finder = page.find_tables()
            for detected in finder.tables:
                rendered = _table_to_markdown(detected.extract())
                if rendered:
                    tables.append(rendered)
        except (AttributeError, TypeError, ValueError):
            # Some PDFs or PyMuPDF builds do not expose table detection.
            pass

        page_text = text
        if tables:
            page_text += "\n\n[Detected tables]\n" + "\n\n".join(tables)
        if not page_text:
            continue

        pages.append(
            {
                **metadata,
                "page_number": page_index + 1,
                "text": page_text,
                "character_count": len(page_text),
            }
        )

    if not pages:
        raise ValueError(f"No extractable text was found in {pdf_path.name}.")
    return {"report_metadata": {**metadata, "page_count": len(pages)}, "pages": pages}


def iter_reports(processed_dir: Path) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Yield parsed reports, skipping derived *_chunks files."""
    for path in sorted(processed_dir.glob("*.json")):
        if path.stem.endswith("_chunks"):
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and payload.get("pages"):
            yield path, payload


def report_key(report: dict[str, Any]) -> tuple[str, int, str]:
    """Identify a report by ticker, fiscal year, and quarter."""
    metadata = {**report.get("report_metadata", {}), **report["pages"][0]}
    return (
        str(metadata.get("ticker", "UNKNOWN")).upper(),
        int(metadata.get("fiscal_year", 0)),
        str(metadata.get("fiscal_quarter", "NA")).upper(),
    )


def ingest_pdf(
    pdf_path: Path,
    output_dir: Path,
    *,
    company: str,
    ticker: str,
    fiscal_year: int,
    fiscal_quarter: str,
    period_end_date: str = "",
    document_type: str = "Quarterly financial report",
    source_url: str = "",
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "company": company.strip(),
        "ticker": ticker.strip().upper(),
        "fiscal_year": int(fiscal_year),
        "fiscal_quarter": fiscal_quarter.strip().upper(),
        "period_end_date": period_end_date,
        "document_type": document_type,
        "source_url": source_url,
        "file_name": pdf_path.name,
    }
    parsed = parse_pdf(pdf_path, metadata)
    stem = f"{metadata['ticker'].lower()}_fy{fiscal_year}_{metadata['fiscal_quarter'].lower()}"
    # Update the file that already holds this report, whatever its name, instead of
    # leaving two competing copies in the corpus.
    existing = [path for path, report in iter_reports(output_dir) if report_key(report) == report_key(parsed)]
    output_path = max(
        existing, key=lambda path: path.stat().st_mtime_ns, default=output_dir / f"{stem}.json"
    )
    output_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def copy_uploaded_pdf(source: Path, raw_reports_dir: Path) -> Path:
    raw_reports_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_reports_dir / source.name
    if source.resolve() != destination.resolve():
        shutil.copy2(source, destination)
    return destination

