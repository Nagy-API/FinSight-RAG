from __future__ import annotations

import re

_CODE = re.compile(r"(```.*?```|`[^`\n]*`)", re.DOTALL)
_BARE_DOLLAR = re.compile(r"(?<!\\)\$")


def escape_dollars(text: str) -> str:
    """Stop Streamlit from rendering the text between two dollar amounts as math."""
    parts = _CODE.split(text)
    parts[::2] = [_BARE_DOLLAR.sub(r"\\$", part) for part in parts[::2]]
    return "".join(parts)
