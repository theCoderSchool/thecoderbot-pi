"""Camera preview for the scan screen: mirrored frame, QR outline, message strip."""
import os
from typing import Optional, Sequence, Tuple

GREEN, YELLOW, FACE, ALERT = (0, 220, 70), (255, 200, 0), (80, 200, 255), (255, 170, 0)


def render_preview(frame_bgr, size: Tuple[int, int], message: str,
                   points: Optional[Sequence] = None, decoded: bool = False, face=None, alert: str = ""):
    """Return a PIL image of `size` (w, h): mirrored camera view, optional QR outline
    (green = read OK, yellow = seen but unreadable), message on a strip at the bottom."""
    import cv2
    from PIL import Image, ImageDraw
    w, h = size
    fh, fw = frame_bgr.shape[:2]
    img = Image.fromarray(cv2.cvtColor(cv2.flip(cv2.resize(frame_bgr, (w, h)), 1), cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(img)
    if points is not None and len(points):
        pts = [(w - 1 - x * w / fw, y * h / fh) for x, y in [tuple(p) for p in points]]  # mirrored + scaled
        d.line(pts + [pts[0]], fill=GREEN if decoded else YELLOW, width=4)
    if face is not None:  # (x, y, w, h) in camera pixels -> square around the face, mirrored like the picture
        fx, fy, bw, bh = face
        left, right = w - 1 - (fx + bw) * w / fw, w - 1 - fx * w / fw
        d.rectangle([left, fy * h / fh, right, (fy + bh) * h / fh], outline=FACE, width=3)
    from .fonts import ellipsize, get_font
    if alert:  # amber bar across the top, e.g. "I can't turn any further!"
        afont = get_font(17)
        d.rectangle([0, 0, w, 28], fill=ALERT)
        d.text((8, 4), ellipsize(alert, lambda t: d.textlength(t, font=afont), w - 16), font=afont, fill=(0, 0, 0))
    if not message:
        return img
    font = get_font(15)
    lines = message.split("\n")  # one line per row in the strip, e.g. location, then what to do
    strip = 8 + 20 * len(lines)
    d.rectangle([0, h - strip, w, h], fill=(0, 0, 0))
    for i, line in enumerate(lines):
        d.text((6, h - strip + 5 + 20 * i), ellipsize(line, lambda t: d.textlength(t, font=font), w - 12),
               font=font, fill="white")
    return img


def save_atomic(img, path: str) -> None:
    """Write a PNG so a viewer never sees a half-written file."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp.png"
    img.save(tmp)
    os.replace(tmp, path)
