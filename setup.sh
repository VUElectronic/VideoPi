#!/usr/bin/env bash
set -euo pipefail


sudo apt update && sudo apt upgrade -y

sudo apt install -y \
    libportaudio2 \
    portaudio19-dev \
    alsa-utils \
    python3-dev

sudo apt install -y \
    python3-pip \
    python3-venv \
    python3-dev \
    build-essential \
    git \
    libopenblas-dev \
    portaudio19-dev \
    alsa-utils


python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install --no-deps openwakeword

bluetoothctl power on



# sudo tee /etc/systemd/system/voicecontrol.service >/dev/null <<EOF
# [Unit]
# Description=VoiceControl Service
# After=network.target

# [Service]
# Type=simple
# User=vu
# Group=vu
# WorkingDirectory=/home/vu/VoiceControl
# ExecStart=SDL_VIDEODRIVER=kmsdrm /home/vu/VoiceControl/venv/bin/python3 /home/vu/VoiceControl/ui.py
# Restart=always
# RestartSec=5
# Environment=PYTHONUNBUFFERED=1

# [Install]
# WantedBy=multi-user.target
# EOF


# sudo systemctl daemon-reload
# sudo systemctl enable voicecontrol.service
# sudo systemctl start voicecontrol.service

# sudo systemctl restart voicecontrol.service