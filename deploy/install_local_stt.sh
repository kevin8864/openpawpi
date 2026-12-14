#!/usr/bin/env bash
# Install offline bilingual (ZH+EN) Sherpa-ONNX SenseVoice-Small INT8 STT (~150ms on Pi 5 CPU).
set -euo pipefail

APP_DIR="${OPENPAWPI_DIR:-/home/pi/openpawpi}"
SHERPA_DIR="${APP_DIR}/workspace/models/sherpa"
mkdir -p "${SHERPA_DIR}"

echo "[1/3] Installing ARM64 sherpa-onnx into OpenPawPi venv..."
"${APP_DIR}/.venv/bin/pip" install --only-binary=:all: sherpa-onnx

echo "[2/3] Downloading SenseVoice-Small INT8 bilingual model (~228MB, ZH+EN+JA+KO)..."
MODEL_NAME="sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
if [ ! -f "${SHERPA_DIR}/${MODEL_NAME}/model.int8.onnx" ]; then
  curl -fsSL "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/${MODEL_NAME}.tar.bz2" -o /tmp/sensevoice.tar.bz2
  tar -xjf /tmp/sensevoice.tar.bz2 -C "${SHERPA_DIR}"
  rm -f /tmp/sensevoice.tar.bz2
fi

echo "[3/3] Verifying local Sherpa-ONNX SenseVoice recognizer..."
PYTHONPATH="${APP_DIR}" "${APP_DIR}/.venv/bin/python3" -c "
from brain.local_stt import LocalSherpaSTT, find_sensevoice_files
print('Model files:', find_sensevoice_files())
stt = LocalSherpaSTT()
print('Loaded OK:', stt._ensure_loaded())
"
echo "Done! Restart openpawpi.service: sudo systemctl restart openpawpi.service"
