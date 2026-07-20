from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .chunking import chunk_report
from .schemas import DocumentChunk


def load_corpus(processed_dir: Path) -> list[DocumentChunk]:
    """Load canonical report JSON files and ignore derived *_chunks files."""
    chunks_by_id: dict[str, DocumentChunk] = {}
    for path in sorted(processed_dir.glob("*.json")):
        if path.stem.endswith("_chunks"):
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and payload.get("pages"):
            for chunk in chunk_report(payload):
                # A report may be re-ingested under a different filename. Stable
                # financial metadata IDs prevent duplicate retrieval results.
                chunks_by_id[chunk.chunk_id] = chunk
    return sorted(chunks_by_id.values(), key=lambda chunk: chunk.chunk_id)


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
