"""Find where each number of an answer is printed on the cited report pages."""

from __future__ import annotations

import re
import unicodedata

# One printed word: left, top, right, bottom, text. Positions are in PDF points.
Word = list
FIGURE = re.compile(
    r"(?<![\w.,٫٬])(?:US)?\$?\s?\d[\d,٬]*(?:[.٫]\d+)?"
    r"(?:\s?(?:%|٪|billion\b|million\b|bn\b|مليارات|مليار|ملايين|مليون|بالمئة|بالمائة|في المئة|في المائة))?"
)
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+")
CITATION = re.compile(r"\[S(\d+)\]")
REFUSAL = re.compile(r"do(?:es)? not contain enough information|لا تحتوي .{0,60}معلومات كافية")
SAME_LINE = 3.5


def _plain_digits(text: str) -> str:
    text = "".join(
        str(unicodedata.digit(char)) if char.isdigit() else char for char in text
    )
    return text.replace("٫", ".").replace("٬", ",").replace("٪", "%")


def _clean(answer: str) -> str:
    text = re.sub(r"[\u202f\u00a0\u2009]", " ", answer).replace("\u2011", "-")
    text = re.sub(r"\*\*|__|`", "", text)
    return re.sub(r"(\d) (?=[%٪])", r"\1", text)


def _paragraphs(answer: str) -> list[str]:
    paragraphs = []
    for line in _clean(answer).splitlines():
        line = line.strip()
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-*:?", cell) for cell in cells):
                continue
            line = f"{cells[0]}: {', '.join(cells[1:])}" if len(cells) > 1 else cells[0]
        line = re.sub(r"^(?:[*•-]|#+|\d+[.)])\s+", "", line)
        if line and not re.fullmatch(r"[-*_]{3,}", line):
            paragraphs.append(line)
    return paragraphs


def _parse(raw: str) -> tuple[str, float, int, str] | None:
    """Return the printed number, its value, its decimals, and its unit."""
    text = _plain_digits(raw)
    number = re.search(r"\d[\d,]*(?:\.\d+)?", text).group().rstrip(",")
    if re.search(r"%|المئة|المائة|بالمئة|بالمائة", text):
        unit = "percent"
    elif re.search(r"billion|bn|مليار", text):
        unit = "billion"
    elif re.search(r"million|ملايين|مليون", text):
        unit = "million"
    elif "$" in text or THOUSANDS.fullmatch(number.split(".")[0]):
        unit = ""
    else:
        return None  # A year, a quarter, or a count.
    decimals = len(number.partition(".")[2])
    return number, float(number.replace(",", "")), decimals, unit


def _match(figure: tuple[str, float, int, str], word: str, following: str) -> int:
    """Score a printed word: 0 for a different number, 2 for the same one, 1 when rounded."""
    core = word.strip("$(),.;:%—–-")
    if not re.fullmatch(r"\d[\d,]*(?:\.\d+)?", core):
        return 0
    _, value, decimals, unit = figure
    printed = float(core.replace(",", ""))
    percent = "%" in word or following.startswith(("%", ")%"))
    if percent or unit == "percent":
        return 2 if percent and unit == "percent" and printed == value else 0
    if unit == "billion":
        if printed == value and following.startswith("billion"):
            return 2
        # Tables print millions, so 62.36 billion appears as 62,360.
        in_billions = printed / 1000
        if "," in core and "." not in core and round(in_billions, decimals) == value:
            return 2 if in_billions == value else 1
        return 0
    if following.startswith("billion"):
        return 0
    return 2 if printed == value else 0


def _keywords(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]{3,}", text.lower())}


def _locate(
    raw: str, words: list[Word], context: set[str], near: float | None
) -> dict[str, list[float]] | None:
    figure = _parse(raw)
    best: tuple[tuple, dict[str, list[float]]] | None = None
    for index, (x0, y0, x1, y1, text) in enumerate(words):
        following = words[index + 1][4] if index + 1 < len(words) else ""
        score = _match(figure, text, following)
        if not score:
            continue
        middle = (y0 + y1) / 2
        row = [word for word in words if abs((word[1] + word[3]) / 2 - middle) < SAME_LINE]
        shared = len(context & _keywords(" ".join(word[4] for word in row)))
        distance = abs(y0 - near) if near is not None else 0
        rank = (score, shared, -distance, -index)
        if best is None or rank > best[0]:
            box = [
                min(word[0] for word in row),
                min(word[1] for word in row),
                max(word[2] for word in row),
                max(word[3] for word in row),
            ]
            best = rank, {"rect": [x0, y0, x1, y1], "row": box}
    return best[1] if best else None


def read_answer(answer: str, pages: list[list[Word]], query: str = "") -> dict:
    """Split an answer into plain paragraphs and place its numbers on the cited pages.

    ``pages`` holds the printed words of each source, in citation order. Every paragraph
    in ``blocks`` is a list of strings and of positions in ``figures``. A figure whose
    number is not printed on a cited page has no place: it was calculated or is wrong.
    """
    blocks: list[list[str | int]] = []
    figures: list[dict] = []
    refused = bool(REFUSAL.search(answer))
    cited: list[int] = []
    near: tuple[int, float] | None = None

    paragraphs = _paragraphs(answer)
    for paragraph in paragraphs:
        for number in CITATION.findall(paragraph):
            source = int(number) - 1
            if not refused and 0 <= source < len(pages) and source not in cited:
                cited.append(source)

    for paragraph in paragraphs:
        citations = [
            (match.start(), int(match.group(1)) - 1)
            for match in CITATION.finditer(paragraph)
            if int(match.group(1)) - 1 in cited
        ]
        context = _keywords(paragraph) | _keywords(query)
        block: list[str | int] = []
        position = 0
        for match in FIGURE.finditer(paragraph):
            raw = match.group().strip()
            if _parse(raw) is None:
                continue
            start = match.end() - len(match.group().lstrip())
            after = [source for at, source in citations if at >= start]
            order = dict.fromkeys(after + [source for _, source in citations] + cited)
            place = None
            for source in order:
                same_page = near[1] if near and near[0] == source else None
                found = _locate(raw, pages[source], context, same_page)
                if found:
                    place = {"source": source, **found}
                    near = source, found["rect"][1]
                    break
            block += [paragraph[position:start], len(figures)]
            figures.append({"raw": raw, "at": place})
            position = match.end()
        block.append(paragraph[position:])
        parts = [
            re.sub(r"\s*\[S\d+\]", "", part) if isinstance(part, str) else part for part in block
        ]
        blocks.append([part for part in parts if part != ""])
    return {"blocks": [block for block in blocks if block], "figures": figures, "cited": cited}
