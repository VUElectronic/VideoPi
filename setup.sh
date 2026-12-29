#!/usr/bin/env bash
# Usage: ./setup.sh             install dependencies
#        ./setup.sh --service   also start automatically at boot
set -euo pipefail
cd "$(dirname "$0")"

sudo apt update

sudo apt install -y vlc-bin vlc-plugin-base


sudo tee -a "/boot/firmware/config.txt" >/dev/null <<'EOF'
# BEGIN pi_video_looper_4k display settings
dtoverlay=vc4-kms-v3d,cma-512
hdmi_force_hotplug=1
hdmi_drive=2
hdmi_enable_4kp60=1
enable_tvout=0
disable_overscan=1
gpu_mem=256
# END pi_video_looper_4k display settings
EOF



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
ExecStart="$PWD/.venv/bin/python" "$PWD/src/main.py"
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable --now video-player.service
fi