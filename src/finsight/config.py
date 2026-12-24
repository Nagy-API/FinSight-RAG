from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(PROJECT_ROOT / ".env")
    except ImportError:
        # The CLI can still report a useful missing-dependency error later.
        pass


@dataclass(slots=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    processed_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "processed")
    raw_reports_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "raw_reports")
    chroma_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "chroma_db")
    collection_name: str = "financial_reports_dense_baseline"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    groq_model: str = "llama-3.3-70b-versatile"
    dense_candidates: int = 12
    sparse_candidates: int = 12
    final_k: int = 5
    rrf_k: int = 60
    max_context_characters: int = 14_000
    # A public deployment must not let visitors change the shared corpus.
    read_only: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv()
        chroma_dir = os.getenv("CHROMA_DIR")
        return cls(
            chroma_dir=Path(chroma_dir) if chroma_dir else cls().chroma_dir,
            read_only=os.getenv("FINSIGHT_READ_ONLY", "") == "1",
            embedding_model=os.getenv(
                "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
            ),
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        )

    @property
    def groq_api_key(self) -> str | None:
        _load_dotenv()
        return os.getenv("GROQ_API_KEY")

    def ensure_directories(self) -> None:
        for directory in (self.processed_dir, self.raw_reports_dir, self.chroma_dir):
            directory.mkdir(parents=True, exist_ok=True)

