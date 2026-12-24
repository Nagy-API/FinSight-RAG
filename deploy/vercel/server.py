"""ASGI entry point for the public, read-only FinSight site on Vercel."""

import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WRITABLE = Path(tempfile.gettempdir()) / "finsight"  # Only the temp folder is writable.
INDEX = WRITABLE / "chroma_db"

if not INDEX.exists():
    shutil.copytree(ROOT / "data" / "chroma_db", INDEX)
os.environ["HOME"] = str(WRITABLE)  # Chroma downloads the ONNX model under the home folder.
os.environ["CHROMA_DIR"] = str(INDEX)
os.environ["FINSIGHT_READ_ONLY"] = "1"
os.environ["ANONYMIZED_TELEMETRY"] = "False"

from streamlit.starlette import App

app = App(ROOT / "app" / "streamlit_app.py")
