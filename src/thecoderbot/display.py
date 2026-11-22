"""Waveshare 2" LCD (ST7789, 240x320) via luma.lcd. Falls back to console."""


class NullDisplay:
    def __init__(self, preview_path: str = ""):
        self.preview_path = preview_path  # dev: write the camera view here so you can open it

    def show(self, title: str, subtitle: str = "", footer: str = ""):
        print(f"[screen] {title} | {subtitle}" + (f"  [{footer}]" if footer else ""))

    def show_frame(self, frame, message: str, points=None, decoded: bool = False, face=None, alert: str = ""):
        if self.preview_path:
            from .preview import render_preview, save_atomic
            save_atomic(render_preview(frame, (320, 240), message, points, decoded, face, alert), self.preview_path)

    def show_eyes(self, title: str, mood: str = "listening", t: float = 0.0, subtitle: str = ""):
        if title != getattr(self, "_eyes_title", None):  # console: say it once, not every frame
            self._eyes_title = title
            print(f"[screen] eyes | {title}")
        if self.preview_path:
            from .preview import render_eyes, save_atomic
            save_atomic(render_eyes((320, 240), title, mood, t, subtitle), self.preview_path)

    def show_qr(self, url: str, caption: str = ""):
        print(f"[screen] QR -> {url}  ({caption})")


class LcdDisplay:
    def __init__(self, rotate=None):
        from luma.core.interface.serial import spi
        from luma.lcd.device import st7789
        if rotate is None:  # 0 = as the panel boots, 2 = upside down (180 degrees)
            from .config import Config
            rotate = Config.from_env().lcd_rotate
        # Waveshare 2inch wiring: DC=GPIO25, RST=GPIO27, CS=CE0, BL=GPIO18
        serial = spi(port=0, device=0, gpio_DC=25, gpio_RST=27, bus_speed_hz=32000000)
        # backlight is driven by gpiozero below; stop luma from claiming GPIO18 via RPi.GPIO
        # luma's st7789 init puts the panel in landscape (MADCTL 0x70), so declare 320x240 with no extra rotation
        self.dev = st7789(serial, width=320, height=240, rotate=rotate, backlight=lambda on: None)
        try:  # backlight on
            from gpiozero import LED
            self._bl = LED(18); self._bl.on()
        except Exception:
            pass

    def show(self, title: str, subtitle: str = "", footer: str = ""):
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (self.dev.width, self.dev.height), (10, 20, 50))
        d = ImageDraw.Draw(img)
        from .fonts import get_font, wrap_text
        y, margin = 16, 12
        for text, size, fill in ((title, 30, "white"), (subtitle, 22, (160, 220, 255))):
            font = get_font(size)
            for line in wrap_text(text, lambda s: d.textlength(s, font=font), img.width - 2 * margin):
                d.text((margin, y), line, font=font, fill=fill)
                y += size + 6
            y += 10
        if footer:  # small line along the bottom, e.g. which location this bot is looking up
            from .fonts import ellipsize
            font = get_font(16)
            d.text((margin, img.height - 28), ellipsize(footer, lambda t: d.textlength(t, font=font), img.width - 2 * margin),
                   font=font, fill=(120, 170, 220))
        self.dev.display(img)

    def show_frame(self, frame, message: str, points=None, decoded: bool = False, face=None, alert: str = ""):
        from .preview import render_preview
        self.dev.display(render_preview(frame, (self.dev.width, self.dev.height), message, points, decoded, face, alert))

    def show_eyes(self, title: str, mood: str = "listening", t: float = 0.0, subtitle: str = ""):
        from .preview import render_eyes
        self.dev.display(render_eyes((self.dev.width, self.dev.height), title, mood, t, subtitle))

    def show_qr(self, url: str, caption: str = ""):
        from PIL import Image, ImageDraw
        from .qrshow import make_qr_image
        from .fonts import get_font
        w, h = self.dev.width, self.dev.height
        lines = caption.split("\n") if caption else [""]
        img = Image.new("RGB", (w, h), "white")
        side = min(w, h - 12 - 18 * len(lines))  # one caption line: 210px, two: 192px
        img.paste(make_qr_image(url, side), ((w - side) // 2, 0))
        d, font = ImageDraw.Draw(img), get_font(14)
        from .fonts import ellipsize
        for i, line in enumerate(lines):
            line = ellipsize(line, lambda t: d.textlength(t, font=font), w - 12)
            d.text((6, h - 4 - 18 * (len(lines) - i)), line, font=font, fill="black")
        self.dev.display(img)
