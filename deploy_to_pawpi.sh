#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAWPI_HOST="${PAWPI_HOST:-puppypi}"
REMOTE_DIR="/home/pi/openpawpi"
PYTHON="${ROOT_DIR}/.venv/bin/python3"
[[ -x "$PYTHON" ]] || PYTHON="python3"

echo "🐾 OpenPawPi deployment is getting ready!"
echo "🧪 Checking local puppy skills..."
(cd "$ROOT_DIR" && "$PYTHON" -m unittest discover -s tests)

echo "📦 Sending autonomy, brain, vision, skills, and personality files to ${PAWPI_HOST}..."
ssh "$PAWPI_HOST" "mkdir -p '$REMOTE_DIR/autonomy' '$REMOTE_DIR/brain' '$REMOTE_DIR/vision' '$REMOTE_DIR/workspace/skills'"
rsync -az "$ROOT_DIR/autonomy/" "$PAWPI_HOST:$REMOTE_DIR/autonomy/"
rsync -az "$ROOT_DIR/brain/" "$PAWPI_HOST:$REMOTE_DIR/brain/"
rsync -az "$ROOT_DIR/vision/" "$PAWPI_HOST:$REMOTE_DIR/vision/"
rsync -az "$ROOT_DIR/workspace/skills/" "$PAWPI_HOST:$REMOTE_DIR/workspace/skills/"
rsync -az "$ROOT_DIR/workspace/IDENTITY.md" "$PAWPI_HOST:$REMOTE_DIR/workspace/IDENTITY.md"
if [[ -f "$ROOT_DIR/workspace/greetings.json" ]]; then
    rsync -az "$ROOT_DIR/workspace/greetings.json" "$PAWPI_HOST:$REMOTE_DIR/workspace/greetings.json"
fi
if [[ -d "$ROOT_DIR/workspace/audio" ]]; then
    ssh "$PAWPI_HOST" "mkdir -p '$REMOTE_DIR/workspace/audio'"
    rsync -az "$ROOT_DIR/workspace/audio/" "$PAWPI_HOST:$REMOTE_DIR/workspace/audio/"
fi

echo "🔄 Restarting OpenPawPi..."
ssh "$PAWPI_HOST" "sudo systemctl restart openpawpi.service && sleep 2"
echo "💚 Checking the robot API..."
ssh "$PAWPI_HOST" "curl --fail --silent --show-error http://127.0.0.1:8090/api/mode"
echo
echo "🎉 OpenPawPi is deployed and ready to play!"
