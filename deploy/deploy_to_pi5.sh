#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SCRIPT_DIR"
HOST=${PI_HOST:-ubuntu@puppypi.local}; DIR=${PI_DIR:-~/openpawpi}; DRY=0; WITH_WHEELS=0
for arg in "$@"; do case "$arg" in --dry-run) DRY=1;; --with-wheels) WITH_WHEELS=1;; esac; done
RSYNC=(rsync -az --delete --exclude .venv --exclude data/ --exclude logs/ --exclude wheels/)
(( DRY )) && RSYNC+=(--dry-run)
"${RSYNC[@]}" ./ "$HOST:$DIR/"
if (( WITH_WHEELS )); then
  WRSYNC=(rsync -az); if [[ "$DRY" -eq 1 ]]; then WRSYNC+=(--dry-run); fi
  "${WRSYNC[@]}" wheels/pi5/ "$HOST:$DIR/wheels/pi5/"; fi
