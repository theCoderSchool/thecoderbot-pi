#!/usr/bin/env bash
# Run on a fresh Raspberry Pi OS (64-bit, Bookworm or Trixie) install, from the repo root.
set -euo pipefail
sudo apt update
sudo apt install -y python3-venv python3-picamera2 python3-opencv python3-gpiozero python3-lgpio \
  espeak-ng libportaudio2 alsa-utils
sudo raspi-config nonint do_spi 0          # enable SPI for the LCD
# smooth servo: hardware PWM on GPIO12 (takes effect after a reboot)
CFG=/boot/firmware/config.txt
if [ -f "$CFG" ] && ! grep -q "^dtoverlay=pwm,pin=12" "$CFG"; then
  echo "dtoverlay=pwm,pin=12,func=4" | sudo tee -a "$CFG" >/dev/null
fi
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e ".[pi]"
mkdir -p models && cd models
if [ ! -d vosk-model-small-en-us-0.15 ]; then
  wget -q https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
  unzip -q vosk-model-small-en-us-0.15.zip && rm *.zip
fi
mkdir -p piper && cd piper
V=https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium
for f in en_US-lessac-medium.onnx en_US-lessac-medium.onnx.json; do
  [ -f "$f" ] || wget -q "$V/$f"
done
cd ../..
[ -f .env ] || cp .env.example .env
echo "Done. Reboot once (sudo reboot) so the servo PWM setting takes effect, then edit .env and run: .venv/bin/thecoderbot   (or install scripts/thecoderbot.service)"
