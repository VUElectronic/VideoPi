#!/usr/bin/env bash
# Usage: ./setup.sh             install dependencies
#        ./setup.sh --service   also start automatically at boot
set -euo pipefail
cd "$(dirname "$0")"

sudo apt update
# sudo apt install -y mpv python3-dbus python3-gi python3-venv \
#     bluetooth bluez libportaudio2

# sudo apt install -y mpv libmpv-dev python3-pip
# pip install python-mpv --break-system-packages
sudo apt install -y vlc-bin vlc-plugin-base


python3 -m venv --system-site-packages .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

if [[ "${1:-}" == "--service" ]]; then
    sudo tee /etc/systemd/system/video-player.service >/dev/null <<EOF
[Unit]
Description=Video player with BLE and voice control
After=bluetooth.service sound.target
Wants=bluetooth.service

[Service]
User=$USER
WorkingDirectory=$PWD
ExecStart="$PWD/.venv/bin/python" main.py
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable --now video-player.service
fi