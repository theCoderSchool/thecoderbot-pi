# thecoderbot-pi

A front-desk demo bot for franchisees. A student shows a Pike13 QR code, the bot greets them by name with their next class, turns its head to follow them, and answers spoken questions via a cloud LLM.

```
camera -> QR -> TCS server -> Pike13 (first name, next class) -> face tracking -> servo pan
mic -> Vosk STT (offline) -> Gemini (franchise's own key) -> espeak-ng TTS -> speaker
```

- Hardware & wiring: [docs/HARDWARE.md](docs/HARDWARE.md)
- Server, pairing & privacy: [docs/SERVER.md](docs/SERVER.md)
- What the bot is told before it talks (editable, no restart): [bot_prompt.txt](bot_prompt.txt)
- Franchisee build guide (step by step): [docs/BUILD_GUIDE.html](docs/BUILD_GUIDE.html)
- Servo and face-tracking settings, tuning tools, troubleshooting: [docs/HARDWARE.md](docs/HARDWARE.md#face-tracking)

## Install on the Pi
```bash
git clone https://github.com/theCoderSchool/thecoderbot-pi.git && cd thecoderbot-pi
./scripts/install_pi.sh
sudo reboot          # once, so the servo's hardware PWM setting takes effect
nano .env            # optional; defaults work. Recommended: SERVO_SPEED=200 and TRACK_MODE=predictive
.venv/bin/thecoderbot     # first run shows a QR: a manager scans it to log in to Pike13 and paste a Google API key
```
Autostart: edit paths in `scripts/thecoderbot.service`, copy to `/etc/systemd/system/`, `sudo systemctl enable --now thecoderbot`.

## Develop on a laptop
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
DEV_MODE=1 thecoderbot     # webcam, typed questions, no servo/LCD
pytest
```

## Status
Server + pairing + client are tested locally against fakes. Hardware paths (servo on hardware PWM, camera, face tracking, LCD) are tested on a Pi. Not yet tested: real Pike13 responses, real Gemini calls, and tracking while the bot is talking.

## License

MIT, see [LICENSE](LICENSE).
