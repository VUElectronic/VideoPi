from pathlib import Path

VIDEO_DIR = Path(__file__).resolve().parent / "videos"
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".m4v", ".ts", ".avi"}

# Modes
RUN_VOICE = False
RUN_BLE = False
VIDEO_LOOPER = True    # True = loop the whole folder, no BLE or voice

# Playback
HWDEC = "drm"           # the Pi's hardware H.265 decoder
MPV_EXTRA_ARGS = [
    "--vo=gpu",
    "--gpu-context=drm",
    "--gpu-hwdec-interop=drmprime",
    "--dither-depth=no",
    "--drm-connector=HDMI-A-1",
    "--drm-mode=3840x2160@25",   # matches your 25 fps video
    "--ao=alsa",
    ]

VLC_EXTRA_ARGS = [
    "--vout=drm_vout", 
    "--aout=alsa"
    ]     # extra VLC options, if needed


VOICE_MATCH = 0.7       # lower = more forgiving, higher = stricter

# Speech
LANGUAGE = "en"
MODEL_SIZE = "SMALL_STREAMING"
KEYTERMS = (
    "building, tower, animation, "
    "floor, flat, lights, on, off, clear, night mode, "
    "rainfall, shooting stars"
)
KEYTERM_BOOST = 2.0
VAD_THRESHOLD = 0.5
TRANSCRIPTION_INTERVAL = 0.5
NEGATIVE_SPEECH_CORRECTIONS = {
    "put him": "podium",
    "flower": "floor",
}
COMMAND_COOLDOWN = 1.5  # ignore the same phrase repeated within this time
SHOW_TRANSCRIPT = True

# Microphone
MIC_DEVICE = None       # None = system default
MIC_SAMPLE_RATE = 48000
MIC_CHANNELS = 1

# BLE
DEVICE_NAME = "Pi-VLC-Player"
SERVICE_UUID = "4b5f0001-6d6f-4f6c-9d7a-52504934564c"
COMMAND_UUID = "4b5f0002-6d6f-4f6c-9d7a-52504934564c"