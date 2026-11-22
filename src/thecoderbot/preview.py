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


EYE_BG, EYE_WHITE, EYE_PUPIL, NOSE = (10, 20, 50), (245, 250, 255), (20, 30, 70), (255, 150, 90)
MOODS = ("listening", "thinking", "speaking", "idle")


def blink_amount(t: float) -> float:
    """How closed the eyelids are at time t (0 = open, 1 = shut): a quick blink every ~4 seconds,
    and a second one soon after now and then so it doesn't look mechanical."""
    for period, offset in ((4.3, 0.0), (11.0, 0.35)):
        phase = (t + offset) % period
        if phase < 0.16:
            return 1.0 - abs(phase - 0.08) / 0.08  # 0 -> 1 -> 0 over 0.16 s
    return 0.0


def render_eyes(size: Tuple[int, int], title: str, mood: str = "listening", t: float = 0.0, subtitle: str = ""):
    """Cartoon face for while the bot talks with a student: a title at the top, two big eyes and a nose.
    mood: listening (wide eyes, pupils drift), thinking (pupils up and to the side, \"Thinking...\" with blinking dots), speaking
    (eyes narrowed a little), idle (calm). `t` is the clock in seconds (drives blinks and movement)."""
    import math
    from PIL import Image, ImageDraw
    from .fonts import ellipsize, get_font, wrap_text
    w, h = size
    img = Image.new("RGB", (w, h), EYE_BG)
    d = ImageDraw.Draw(img)
    font = get_font(26)
    lines = wrap_text(title, lambda s: d.textlength(s, font=font), w - 24)
    if len(lines) > 2:  # two lines at most: fold the rest into the second and cut it with an ellipsis
        lines = [lines[0], " ".join(lines[1:])]
    if len(lines) == 2:
        lines[1] = ellipsize(lines[1], lambda s: d.textlength(s, font=font), w - 24)
    for i, line in enumerate(lines):
        d.text((w / 2, 10 + 32 * i), line, font=font, fill="white", anchor="mt")

    r = int(min(w, h) * 0.215)  # eye radius
    cy = int(h * 0.57)
    ex = (int(w * 0.3), int(w * 0.7))
    lid = blink_amount(t)
    squint = 0.18 if mood == "speaking" else 0.0
    ry = max(2, int(r * (1 - max(lid, squint))))
    # where the pupils look
    if mood == "thinking":
        px, py = r * 0.35, -r * 0.45
    elif mood == "idle":
        px, py = 0.0, 0.0
    else:
        px, py = math.sin(t * 0.9) * r * 0.22, math.sin(t * 0.55 + 1) * r * 0.1
    for x in ex:
        d.ellipse([x - r, cy - ry, x + r, cy + ry], fill=EYE_WHITE)
        if lid < 0.6:
            pr = int(r * 0.48)
            ox, oy = px, py * (ry / r)
            d.ellipse([x + ox - pr, cy + oy - pr, x + ox + pr, cy + oy + pr], fill=EYE_PUPIL)
            d.ellipse([x + ox - pr * 0.45, cy + oy - pr * 0.6, x + ox + pr * 0.05, cy + oy - pr * 0.1], fill=EYE_WHITE)
    ny = cy + int(r * 0.95)
    d.ellipse([w / 2 - 15, ny - 11, w / 2 + 15, ny + 11], fill=NOSE)
    if mood == "thinking":  # "Thinking" with three dots that light up one after another, then all blink off
        tf = get_font(26)
        word = "Thinking"
        total = d.textlength(word, font=tf) + 6 + 3 * 17
        x0 = (w - total) / 2
        d.text((x0, h - 8), word, font=tf, fill=(160, 220, 255), anchor="ls")
        lit = int(t * 2.5) % 5  # 0..4: no dots, 1, 2, 3 dots, then 3 dots again (a pause) before they blink off
        for i in range(3):
            on = lit > i and lit <= 4
            cx = x0 + d.textlength(word, font=tf) + 10 + 17 * i
            d.ellipse([cx - 6, h - 19, cx + 6, h - 7], fill=(160, 220, 255) if on else EYE_BG)
    if subtitle:
        sf = get_font(16)
        d.text((w / 2, h - 6), ellipsize(subtitle, lambda s: d.textlength(s, font=sf), w - 16),
               font=sf, fill=(160, 220, 255), anchor="ms")
    return img
