#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OFFLINE=0; [[ "${1:-}" == "--offline" ]] && OFFLINE=1
python3 -m venv "$ROOT/.venv"
if (( OFFLINE )); then
  if command -v sudo >/dev/null && compgen -G "$ROOT/wheels/pi5/debs/*.deb" >/dev/null; then sudo dpkg -i "$ROOT"/wheels/pi5/debs/*.deb || true; fi
  "$ROOT/.venv/bin/pip" install --no-index --find-links "$ROOT/wheels/pi5" -r "$ROOT/requirements/rpi.txt"
else
  "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements/rpi.txt"
  "$ROOT/.venv/bin/pip" install certifi edge-tts sounddevice nanobot-ai || true
fi
cat > "$ROOT/.env.example" <<'EOF'
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:2b
OPENPAWPI_SYNC_REMOTE=
EOF
echo "Install systemd units from $ROOT/deploy/systemd and enable them."
# Configure OPENPAWPI_GIT_REMOTE for private GitHub memory sync.
