#!/usr/bin/env bash
# Download a Piper voice into models/piper/. Run from the repo root.
#   scripts/get_voice.sh amy medium            -> en_US-amy-medium
#   scripts/get_voice.sh alba medium en_GB     -> en_GB-alba-medium
# Hear samples first: https://rhasspy.github.io/piper-samples/
# Then set PIPER_VOICE=models/piper/<voice>.onnx in .env and restart.
set -euo pipefail
name=${1:?usage: get_voice.sh <name> <quality: low|medium|high> [locale, default en_US]}
quality=${2:?quality: low, medium or high}
locale=${3:-en_US}
voice="${locale}-${name}-${quality}"
base="https://huggingface.co/rhasspy/piper-voices/resolve/main/${locale%%_*}/${locale}/${name}/${quality}"
mkdir -p models/piper && cd models/piper
for f in "${voice}.onnx" "${voice}.onnx.json"; do
  [ -f "$f" ] || curl -fL --progress-bar -o "$f" "${base}/${f}"
done
echo "Got models/piper/${voice}.onnx"
echo "Try it: PIPER_VOICE=models/piper/${voice}.onnx in .env, then restart the bot."
