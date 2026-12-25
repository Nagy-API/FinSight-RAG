"""Build the generated files of the public site from the source PDFs.

python tools/build_site.py            build the pages, and ask Groq for examples not saved yet
python tools/build_site.py --pages    build the pages only

Delete web/site.json first to ask every example again.
"""

import argparse
import io
import json
from concurrent.futures import ThreadPoolExecutor

import pymupdf
from PIL import Image

from finsight.config import PROJECT_ROOT, Settings
from finsight.corpus import load_corpus
from finsight.pipeline import FinSightRAG
from finsight.web import Assistant

WEB = PROJECT_ROOT / "web"
WORDS = PROJECT_ROOT / "data" / "page_words.json"
SITE = WEB / "site.json"
SMALL = (170, 220)
COLUMNS = 9
EXAMPLES = [
    "ما هو التدفق النقدي التشغيلي لأمازون في آخر 12 شهر؟",
    "How did Meta's net income change year over year?",
    "Who earned more in the December 2024 quarter, Apple or Meta?",
    "What was Apple's revenue in 2015?",
]


def build_pages() -> dict:
    chunks = load_corpus(PROJECT_ROOT / "data" / "processed")
    pages = sorted({(chunk.ticker, chunk.page_number, chunk.file_name) for chunk in chunks})
    keys, words, images = [], {}, []
    for ticker, number, file_name in pages:
        page = pymupdf.open(PROJECT_ROOT / "data" / "raw_reports" / file_name)[number - 1]
        if (page.rect.width, page.rect.height) != (612, 792):
            raise SystemExit(f"{file_name} page {number} is not Letter size; the site expects it.")
        key = f"{ticker}-{number}"
        keys.append(key)
        words[key] = [
            [*(round(value, 1) for value in word[:4]), word[4]] for word in page.get_text("words")
        ]
        pixels = page.get_pixmap(matrix=pymupdf.Matrix(2.4, 2.4)).tobytes("png")
        images.append(Image.open(io.BytesIO(pixels)).convert("RGB"))

    (WEB / "pages").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                lambda item: item[1].save(WEB / "pages" / f"{item[0]}.webp", quality=70, method=6),
                zip(keys, images),
            )
        )
    rows = -(-len(keys) // COLUMNS)
    atlas = Image.new("RGB", (SMALL[0] * COLUMNS, SMALL[1] * rows), "white")
    for index, image in enumerate(images):
        place = (index % COLUMNS * SMALL[0], index // COLUMNS * SMALL[1])
        atlas.paste(image.resize(SMALL, Image.LANCZOS), place)
    atlas.save(WEB / "atlas.webp", quality=82, method=6)
    WORDS.write_text(
        json.dumps(words, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    return {"keys": keys, "columns": COLUMNS}


def build_examples(saved: list[dict]) -> list[dict]:
    known = {example["q"]: example for example in saved}
    assistant = Assistant(
        lambda: FinSightRAG(Settings.from_env()), json.loads(WORDS.read_text(encoding="utf-8"))
    )
    return [
        known.get(question) or {"q": question, "events": list(assistant.events(question))}
        for question in EXAMPLES
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="keep the saved examples")
    options = parser.parse_args()
    saved = json.loads(SITE.read_text(encoding="utf-8")) if SITE.exists() else {"examples": []}
    saved["atlas"] = build_pages()
    if not options.pages:
        saved["examples"] = build_examples(saved["examples"])
    SITE.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
