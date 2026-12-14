#!/usr/bin/env bash
# Install ultra-fast offline Piper ONNX TTS (~150ms on Pi 5 CPU) + pre-warm 0ms WAV phrase cache.
set -euo pipefail

APP_DIR="${OPENPAWPI_DIR:-/home/pi/openpawpi}"
PIPER_DIR="${APP_DIR}/workspace/models/piper"
mkdir -p "${PIPER_DIR}"

echo "[1/3] Downloading ARM64 Piper TTS binary..."
if [ ! -x "${PIPER_DIR}/piper/piper" ]; then
  curl -fsSL "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_aarch64.tar.gz" -o /tmp/piper_arm64.tar.gz
  tar -xzf /tmp/piper_arm64.tar.gz -C "${PIPER_DIR}"
  rm -f /tmp/piper_arm64.tar.gz
fi

echo "[2/3] Downloading Chinese neural voice model (zh_CN-huayan-medium, ~60MB)..."
MODEL_BASE="https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN/huayan/medium"
if [ ! -f "${PIPER_DIR}/zh_CN-huayan-medium.onnx" ]; then
  curl -fsSL "${MODEL_BASE}/zh_CN-huayan-medium.onnx" -o "${PIPER_DIR}/zh_CN-huayan-medium.onnx"
  curl -fsSL "${MODEL_BASE}/zh_CN-huayan-medium.onnx.json" -o "${PIPER_DIR}/zh_CN-huayan-medium.onnx.json"
fi

echo "[3/3] Pre-warming 0ms WAV cache for common PawPi replies..."
PYTHONPATH="${APP_DIR}" "${APP_DIR}/.venv/bin/python3" -c "
from brain.fast_tts import prewarm_phrase_cache
n = prewarm_phrase_cache()
print(f'OK: Pre-warmed {n} instant 0ms WAV phrases in workspace/audio/tts_cache/')
"
echo "Done! Restart openpawpi.service: sudo systemctl restart openpawpi.service"
