# Hardware & Wiring

| Part | Role |
|---|---|
| Raspberry Pi 4 (4GB) + SD card + 5V power | Brain |
| Arducam 5MP (OV5647) | QR + face detection (CSI ribbon, `picamera2`) |
| Waveshare 2" LCD (ST7789, 240x320) | Face/status/greeting display (SPI) |
| NUROUM A05U USB speakerphone | Mic + speaker (USB) |
| SG90 servo | Head pan |
| Dupont wires, 2nd 5V adapter | Wiring / servo power |

## Waveshare 2" LCD -> Pi (SPI0)
VCC 3.3V (pin 1) · GND (pin 6) · DIN GPIO10 (pin 19) · CLK GPIO11 (pin 23) · CS GPIO8 (pin 24) · DC GPIO25 (pin 22) · RST GPIO27 (pin 13) · BL GPIO18 (pin 12)

## SG90 servo
Orange/yellow signal -> GPIO17 (pin 11). Red -> **external 5V** (second adapter, via a cut-open cable or breakout), brown -> external GND **and** a Pi GND pin (common ground). Don't power servos from the Pi's 5V pin under load; brownouts will reboot the Pi.
GPIO17 is driven by `pigpiod` for jitter-free pulses. Change with `SERVO_GPIO`.

## Camera
Ribbon into the CAMERA (CSI) port, blue side facing the Ethernet port. Check with `rpicam-hello`.

## Audio
Plug in the speakerphone; set it as default in `alsamixer`/`raspi-config` > System > Audio. Test: `espeak-ng hello` and `arecord -d3 t.wav`.

## Mechanics
Mount the camera + a head (3D print/cardboard) on the servo horn; the screen can sit fixed on the body. Keep the camera on the head so tracking closes the loop. If the head turns the wrong way, set `invert=True` in `PanController`.
