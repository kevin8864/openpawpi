#!/usr/bin/env bash
# Install natural bilingual offline Kokoro v1.1-zh INT8 TTS (via sherpa-onnx, ~147MB) for OpenPawPi.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
MODELS_DIR="${ROOT_DIR}/workspace/models"
TARGET_DIR="${MODELS_DIR}/kokoro-int8-multi-lang-v1_1"
URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_1.tar.bz2"

mkdir -p "${MODELS_DIR}"
if [[ ! -f "${TARGET_DIR}/model.int8.onnx" ]]; then
  echo "[openpawpi] Downloading Kokoro v1.1-zh INT8 bilingual TTS (~147MB)..."
  curl -L --fail --progress-bar "${URL}" -o /tmp/kokoro-int8-multi-lang-v1_1.tar.bz2
  echo "[openpawpi] Extracting to ${MODELS_DIR}..."
  tar -xjf /tmp/kokoro-int8-multi-lang-v1_1.tar.bz2 -C "${MODELS_DIR}"
  rm -f /tmp/kokoro-int8-multi-lang-v1_1.tar.bz2
fi

echo "[openpawpi] Kokoro v1.1-zh INT8 ready at ${TARGET_DIR}!"
ls -lh "${TARGET_DIR}/model.int8.onnx" "${TARGET_DIR}/voices.bin"
