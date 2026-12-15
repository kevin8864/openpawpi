#!/usr/bin/env bash
# Enable Mode B (Hands-Free Wake-Word Auto-Start) on Raspberry Pi 5 without touching Hiwonder factory ROS2.
set -euo pipefail
APP_DIR="${OPENPAWPI_DIR:-/home/pi/openpawpi}"
sudo tee /etc/systemd/system/openpawpi.service >/dev/null <<EOF
[Unit]
Description=OpenPawPi Mode B (Hands-Free Wake-Word AI Brain)
After=network-online.target sound.target ollama.service
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=${APP_DIR}
Environment="OPENPAWPI_AUTO_SHUTDOWN=1"
Environment="XDG_RUNTIME_DIR=/run/user/1000"
Environment="PYTHONPATH=${APP_DIR}"
ExecStart=/bin/bash -lc 'for i in {1..45}; do nc -z 127.0.0.1 9090 2>/dev/null && break; sleep 1; done; source ${APP_DIR}/workspace/.config_gemini_key.sh 2>/dev/null || true; exec ${APP_DIR}/.venv/bin/python3 -m brain.wake_daemon --tts'
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now openpawpi.service
echo "OK: OpenPawPi Mode B enabled! Stop anytime: sudo systemctl stop openpawpi | Disable: sudo systemctl disable openpawpi"
