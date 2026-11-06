#!/usr/bin/env bash
# Run on a fresh Raspberry Pi OS (Bookworm, 32/64-bit) install, from the repo root.
set -euo pipefail
sudo apt update
sudo apt install -y python3-venv python3-picamera2 python3-opencv pigpio python3-pigpio \
  espeak-ng libportaudio2 libatlas-base-dev
sudo systemctl enable --now pigpiod
sudo raspi-config nonint do_spi 0          # enable SPI for the LCD
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -e ".[pi]"
mkdir -p models && cd models
if [ ! -d vosk-model-small-en-us-0.15 ]; then
  wget -q https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
  unzip -q vosk-model-small-en-us-0.15.zip && rm *.zip
fi
cd ..
[ -f .env ] || cp .env.example .env
echo "Done. Edit .env, then: .venv/bin/pidemo   (or install scripts/pidemo.service)"
