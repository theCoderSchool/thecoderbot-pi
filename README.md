# PiDemoCode

A front-desk demo bot for franchisees. A student shows a Pike13 QR code, the bot greets them by name with their next class, turns its head to follow them, and answers spoken questions via a cloud LLM.

```
camera -> QR -> Pike13 (name, next session) -> face tracking -> servo pan
mic -> Vosk STT (offline) -> Claude -> espeak-ng TTS -> speaker
```

- Hardware & wiring: [docs/HARDWARE.md](docs/HARDWARE.md)
- Pike13 setup & privacy: [docs/PIKE13.md](docs/PIKE13.md)

## Install on the Pi
```bash
git clone <this repo> PiDemoCode && cd PiDemoCode
./scripts/install_pi.sh
nano .env            # Pike13 + Anthropic keys
.venv/bin/pidemo
```
Autostart: edit paths in `scripts/pidemo.service`, copy to `/etc/systemd/system/`, `sudo systemctl enable --now pidemo`.

## Develop on a laptop
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
DEV_MODE=1 pidemo     # webcam, typed questions, no servo/LCD
pytest
```

## Status
Skeleton: logic is unit-tested; hardware paths (LCD, servo, picamera2, Vosk) are untested on real hardware yet.
