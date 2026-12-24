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
        raise SystemExit("Run the app or a hybrid evaluation once to build data/chroma_db first.")
    # Copy named folders only, so .env and other local files are never uploaded.
    for folder in ("app", "src", ".streamlit", "data/processed", "data/chroma_db"):
        shutil.rmtree(OUTPUT / folder, ignore_errors=True)
        shutil.copytree(ROOT / folder, OUTPUT / folder, ignore=IGNORE)
    (OUTPUT / ".streamlit" / "secrets.toml").unlink(missing_ok=True)
    # Vercel installs packages outside site-packages, which Streamlit takes for a source
    # checkout, and then it does not serve its own web page.
    with (OUTPUT / ".streamlit" / "config.toml").open("a", encoding="utf-8") as config:
        config.write("\n[global]\ndevelopmentMode = false\n")
    (OUTPUT / "data" / "raw_reports").mkdir(exist_ok=True)
    (OUTPUT / "data" / "raw_reports" / ".keep").touch()
    for name in ("server.py", "requirements.txt"):
        shutil.copy2(HERE / name, OUTPUT / name)
    (OUTPUT / ".python-version").write_text("3.12\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
