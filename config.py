from pathlib import Path

VIDEO_DIR = Path(__file__).resolve().parent / "videos"


RUN_VOICE = False
RUN_BLE = True
VIDEO_LOOPER = False

# VIDEO_DIR = "./videos"

#////////////////////////////////////////////////////////////////////////////////////
VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".mov", ".m4v", ".ts", ".avi"
}

KEYTERMS = (
    "building, tower, animation, "
    "floor, flat, lights, on, off, clear, night mode, "
    "rainfall, shooting stars"
)

NEGATIVE_SPEECH_CORRECTIONS = {
    "of": "off",
    "put him": "podium",
    "flower": "floor",
}


# Moonshine options
LANGUAGE = "en"
# MODEL_SIZE = "TINY_STREAMING"
MODEL_SIZE = "SMALL_STREAMING"

KEYTERM_BOOST = 2.0 
VAD_THRESHOLD = 0.5
TRANSCRIPTION_INTERVAL = 0.5

# Command listening
COMMAND_SESSION_TIMEOUT = 120
COMMAND_COOLDOWN = 1.5
COMMAND_CLEAR_WORD = "clear"

# Microphone
MIC_DEVICE = 1          # None = default microphone
MIC_SAMPLE_RATE = 48000
MIC_CHANNELS = 1

# Debugging
SHOW_TRANSCRIPT = True




# BLE Configuration

SERVICE_UUID = "4b5f0001-6d6f-4f6c-9d7a-52504934564c"
COMMAND_UUID = "4b5f0002-6d6f-4f6c-9d7a-52504934564c"

DEVICE_NAME = "Pi-VLC-Player"