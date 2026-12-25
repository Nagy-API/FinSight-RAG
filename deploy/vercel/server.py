"""ASGI entry point for the public FinSight site on Vercel."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

ROOT = Path(__file__).resolve().parent
INDEX = Path(tempfile.gettempdir()) / "finsight" / "chroma_db"  # Only the temp folder is writable.

if not INDEX.exists():
    shutil.copytree(ROOT / "data" / "chroma_db", INDEX)
os.environ["CHROMA_DIR"] = str(INDEX)
os.environ["ANONYMIZED_TELEMETRY"] = "False"
ONNXMiniLM_L6_V2.DOWNLOAD_PATH = ROOT / "model"  # Filled by fetch_model.py during the build.
sys.path.insert(0, str(ROOT / "src"))

from finsight.pipeline import FinSightRAG
from finsight.web import create_app

app = create_app(
    FinSightRAG,
    json.loads((ROOT / "data" / "page_words.json").read_text(encoding="utf-8")),
)
