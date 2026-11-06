"""Waveshare 2" LCD (ST7789, 240x320) via luma.lcd. Falls back to console."""


class NullDisplay:
    def show(self, title: str, subtitle: str = ""):
        print(f"[screen] {title} | {subtitle}")


class LcdDisplay:
    def __init__(self):
        from luma.core.interface.serial import spi
        from luma.lcd.device import st7789
        # Waveshare 2inch wiring: DC=GPIO25, RST=GPIO27, CS=CE0, BL=GPIO18
        serial = spi(port=0, device=0, gpio_DC=25, gpio_RST=27, bus_speed_hz=32000000)
        self.dev = st7789(serial, width=240, height=320, rotate=1, bgr=True)
        try:  # backlight on
            from gpiozero import LED
            self._bl = LED(18); self._bl.on()
        except Exception:
            pass

    def show(self, title: str, subtitle: str = ""):
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (self.dev.width, self.dev.height), (10, 20, 50))
        d = ImageDraw.Draw(img)
        d.text((10, 20), title, fill="white")
        d.text((10, 60), subtitle, fill=(160, 220, 255))
        self.dev.display(img)
