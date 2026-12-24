from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .chunking import chunk_report
from .ingestion import iter_reports, report_key
from .schemas import DocumentChunk


def load_corpus(processed_dir: Path) -> list[DocumentChunk]:
    """Load canonical report JSON files and ignore derived *_chunks files."""
    # A report may exist under two filenames. Use the newest file as a whole;
    # merging both would mix chunks from different parses of the same page.
    newest: dict[tuple[str, int, str], tuple[int, dict[str, Any]]] = {}
    for path, payload in iter_reports(processed_dir):
        key = report_key(payload)
        modified = path.stat().st_mtime_ns
        if key not in newest or modified >= newest[key][0]:
            newest[key] = (modified, payload)
    chunks = [chunk for _, payload in newest.values() for chunk in chunk_report(payload)]
    return sorted(chunks, key=lambda chunk: chunk.chunk_id)


def save_chunks(chunks: list[DocumentChunk], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "chunking_config": {
            "strategy": "recursive_parent_child",
            "chunk_size": 900,
            "chunk_overlap": 120,
            "total_chunks": len(chunks),
        },
        "chunks": [asdict(chunk) for chunk in chunks],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
