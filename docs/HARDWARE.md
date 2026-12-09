# Hardware & Wiring

| Part | Role |
|---|---|
| Raspberry Pi 4 or 5 (4GB) + SD card + 5V power | Brain |
| Arducam 5MP (OV5647) | QR + face detection (CSI ribbon, `picamera2`) |
| Waveshare 2" LCD (ST7789, 240x320) | Face/status/greeting display (SPI) |
| NUROUM A05U USB speakerphone | Mic + speaker (USB) |
| SG90 servo | Head pan |
| Dupont wires (3) | Servo wiring (the LCD has its own 8 wires) |

## Waveshare 2" LCD -> Pi (SPI0)
VCC 3.3V (pin 1) · GND (pin 6) · DIN GPIO10 (pin 19) · CLK GPIO11 (pin 23) · CS GPIO8 (pin 24) · DC GPIO25 (pin 22) · RST GPIO27 (pin 13) · BL GPIO18 (pin 12)

## SG90 servo
Orange/yellow signal -> **GPIO12 (pin 32)**. Red -> 5V (pin 4). Brown -> GND (pin 9).

GPIO12 is one of the Pi's two hardware PWM pins, so the Pi's PWM block times the pulses and the servo does not jitter. (Software pulses on an ordinary pin such as GPIO17 are timed by the CPU and shake whenever the Pi is busy with the camera.) One-time setup on the Pi:

```bash
echo "dtoverlay=pwm,pin=12,func=4" | sudo tee -a /boot/firmware/config.txt
sudo reboot
# after the reboot:
cd ~/thecoderbot-pi && .venv/bin/pip install rpi-hardware-pwm
```

`SERVO_GPIO=12` (or 13) uses hardware PWM; any other number falls back to software pulses. If hardware PWM can't start, the bot says so on startup and falls back to software pulses. Test with `.venv/bin/python scripts/servo_test.py`.

`scripts/install_pi.sh` adds the `dtoverlay` line for you; reboot once afterwards. On a Pi 5 the PWM lives on `pwmchip2` (Pi 4: `pwmchip0`); the code picks the right one. `ls /sys/class/pwm` should list a `pwmchip` after the reboot.

The servo is powered from the Pi's own 5V (pin 4) and ground (pin 9), so it needs no second supply. Use the Pi's official power adapter. Check the Pi isn't undervolted while the head moves with `scripts/servo_test.py` (it prints `vcgencmd get_throttled` before and after).

### Servo range
An SG90 is a positional servo with about 180 degrees of travel (not a continuous-rotation one), so the head can turn roughly 90 degrees each way from centre. The bot limits itself to `TRACK_MIN_ANGLE=20` .. `TRACK_MAX_ANGLE=160` (90 = straight ahead) so the horn never hits its stop. Before widening them, run `.venv/bin/python scripts/servo_test.py range`: it holds centre, then sweeps right and left in 5-degree steps so you can see where the horn stops or the mount blocks it. When the head reaches a limit while someone is still further out, the screen shows an amber banner, "I can't turn any further!".

## Face tracking
The camera rides on the head, so the bot steers by where your face sits in the picture. It keeps looking for you while it talks, and swings back to centre when nobody has been seen for `RECENTER_SECONDS`.

Recommended settings for the SG90 on hardware PWM (put them in `.env`; no `source` needed, the app reads it itself):

```
SERVO_SPEED=200        # degrees/second the head glides at
TRACK_MODE=predictive  # smooth, acts on every frame (default "step" = click, wait, look again)
```

| Setting | Default | What it does |
|---|---|---|
| `SERVO_SPEED` | 90 | Glide speed in degrees/second. Use 200 with `TRACK_MODE=predictive` |
| `TRACK_MODE` | step | `step` or `predictive` (predictive allows for the delay between moving and seeing the move) |
| `TRACK_THREADED` | 1 | Face detection on its own thread (about 10 checks/s instead of about 4). `0` = old single loop |
| `TRACK_GAIN` | 0.5 | Predictive only: share of the remaining turn made per frame. 0.4 if it buzzes, 0.6 if sluggish |
| `TRACK_LAG` | 0.15 | Predictive only: seconds from moving the head to seeing it in the picture |
| `TRACK_STEP` / `TRACK_MAX_STEP` / `TRACK_WAIT` | 2 / 10 / 0.3 | Step mode: degrees per step, biggest step, pause after each step |
| `TRACK_INVERT` | 0 | `1` if the head turns away from you |
| `TRACK_MIN_ANGLE` / `TRACK_MAX_ANGLE` | 20 / 160 | How far the head may turn (see Servo range) |
| `TRACK_FOV` | 62 | Camera's horizontal view in degrees (Pi camera v2: 62, v3: 66) |
| `CHAT_FACE` | 1 | While chatting with a student the screen shows cartoon eyes and the head holds still. `0` = camera view with the head still following |
| `CHAT_IDLE_SECONDS` | 60 | End a chat after this long with no question or answer |
| `RECENTER_SECONDS` | 3 | No face for this long: head returns to centre |
| `LOST_FACE_SECONDS` | 8 | No face for this long: the chat ends and the bot goes idle |
| `PREVIEW_FPS` | 8 | LCD camera-view refresh. Lower (e.g. 5) leaves more CPU for tracking |

Face detection ignores false hits: it prefers the face nearest the last one, ignores much smaller boxes, and does not flip direction on its own. A "face" that is gone within 2.5 seconds of the head turning to it is remembered as a false hit, and that spot in the room is ignored for a minute (so a poster does not keep pulling the head toward it). A new face (nobody was being followed) has to be seen four times in a row in the same place, and a face that appears far from the last one three times, before the head turns toward it. This stops a poster or shadow at the edge of the picture pulling the head around. With `DEBUG=1` the log says `new face at ... waiting for 3 more sightings` when it is waiting.

### Chat mode
Once a student has scanned their QR code, the bot stops following and the screen changes to a cartoon face (two eyes and a nose) with "Hi Ada, ask me anything!" at the top. The face shows what the bot is doing: wide eyes while it listens, eyes looking up with "Thinking..." and blinking dots while it thinks, and slightly narrowed eyes while it speaks. The head holds where it was (facing the student, who just held the QR code up), which also keeps motor noise away from the microphone and frees the Pi's processor for speech. The camera is not used during the chat: a student's face is not always in view while they talk. The chat ends after `CHAT_IDLE_SECONDS` (60) with no question or answer, and the head swings back to centre. Set `CHAT_FACE=0` to go back to the camera view with the head following (that mode also ends the chat when the face is lost for `LOST_FACE_SECONDS`).

### Tuning tools
Run these on the Pi from `~/thecoderbot-pi` with the service stopped (`sudo systemctl stop thecoderbot`). Each shows the camera view and instructions on the LCD.

```bash
.venv/bin/python scripts/servo_test.py            # servo health: big moves, 1-degree steps, power
.venv/bin/python scripts/servo_test.py range      # find the safe turning range
.venv/bin/python scripts/track_diag.py vision     # camera + detection only: updates/s, % faces found
.venv/bin/python scripts/track_diag.py latency    # servo + camera only: how long the head takes to settle
.venv/bin/python scripts/track_diag.py detect     # compare detector settings; missed frames saved to ./diag_missed/
DEBUG=1 .venv/bin/thecoderbot                          # live log: [track] lines and "N face checks/s"
```

Healthy numbers: `vision` 20+ updates/s with the face found about 100% of the time; `latency` settling about 0.2-0.25 s; `DEBUG` log shows about 10 face checks/s with `direction flipped 0x`.

### Troubleshooting
- **Nothing moves / "hardware PWM not available"**: confirm the `dtoverlay` line is in `/boot/firmware/config.txt`, reboot, and check `ls /sys/class/pwm`.
- **Jerky head**: software pulses are in use (see above), or the Pi's power supply sags when the servo moves (use the official adapter and a good USB-C cable).
- **Turns the wrong way**: `TRACK_INVERT=1`.
- **Gets lost when you move fast or stand far back**: keep `TRACK_THREADED=1`, `TRACK_MODE=predictive`, `SERVO_SPEED=200`; stay within about 2 m; try `PREVIEW_FPS=5`.
- **Buzzes or overshoots**: lower `TRACK_GAIN`, or go back to `TRACK_MODE=step`.
- **Head swings toward something for no reason**: a static object the detector takes for a face (look for `new face at 0.1x of width` lines in the `DEBUG=1` log, always at the same place). Move it out of the camera's view, or tell us the numbers.
- **"aplay: audio open error" and no voice**: the default sound output is not the speakerphone (often HDMI with nothing plugged in). Run `aplay -l`, then set `AUDIO_OUTPUT=` in `.env` to part of the speakerphone's name (for example `USB`).
- **Orange outline on the camera view**: the QR detector sees something QR-like it cannot read (green = decoded). Harmless.
- **Face not found indoors**: improve the light on your face; the detector needs a face of about 60 px or more.

## Class times
The bot says a student's next class the way a person would: "today at 5pm", "tomorrow at 4:30pm", "on Wednesday at 4pm" (a week or more away: "on Wednesday, November 20 at 4pm"). Times are converted to local time using `TIMEZONE` in `.env` (an IANA name such as `America/Los_Angeles`). If it is blank the Pi's own timezone is used, which is UTC on a fresh Pi: set `TIMEZONE`, or `sudo raspi-config` > Localisation Options > Timezone.
