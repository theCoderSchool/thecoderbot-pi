"""Readable fonts and word wrapping for the LCD (Pillow's default bitmap font is ~10px)."""
from functools import lru_cache
from typing import Callable, List

_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "DejaVuSans.ttf",
)


@lru_cache(maxsize=None)
def get_font(size: int):
    from PIL import ImageFont
    for path in _CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)  # scalable default, Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()      # last resort: tiny fixed font


def wrap_text(text: str, measure: Callable[[str], float], max_width: float) -> List[str]:
    """Greedy word wrap. A single word wider than max_width gets its own line."""
    lines: List[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and measure(trial) > max_width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def ellipsize(text: str, measure, max_width: float) -> str:
    """Shorten `text` with an ellipsis so measure(text) fits in max_width (never returns more than needed)."""
    if measure(text) <= max_width:
        return text
    while text and measure(text + "\u2026") > max_width:
        text = text[:-1]
    return text + "\u2026"
