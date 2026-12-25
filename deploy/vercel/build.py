"""Assemble the files that Vercel needs in tmp/vercel/finsight-rag."""

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "tmp" / "vercel" / "finsight-rag"
IGNORE = shutil.ignore_patterns("__pycache__", "*.egg-info", "*_chunks.json")


def main() -> None:
    index = ROOT / "data" / "chroma_db"
    if not (index / "chroma.sqlite3").exists():
        raise SystemExit("Ask a question or run a hybrid evaluation once to build data/chroma_db first.")
    # Copy named folders only, so .env and other local files are never uploaded.
    for old in ("app", ".streamlit", "data", "src", "public"):
        shutil.rmtree(OUTPUT / old, ignore_errors=True)
    for folder in ("src", "data/processed", "data/chroma_db"):
        shutil.copytree(ROOT / folder, OUTPUT / folder, ignore=IGNORE)
    shutil.copy2(ROOT / "data" / "page_words.json", OUTPUT / "data")
    # Vercel serves "public" itself, so the page opens before the Python server wakes up.
    shutil.copytree(ROOT / "web", OUTPUT / "public")
    (OUTPUT / "data" / "raw_reports").mkdir()
    (OUTPUT / "data" / "raw_reports" / ".keep").touch()
    for name in ("server.py", "fetch_model.py", "requirements.txt", "vercel.json"):
        shutil.copy2(HERE / name, OUTPUT / name)
    (OUTPUT / ".python-version").write_text("3.12\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
