import re
import json
import config as config
from pathlib import Path
import vlc as vlc
from ble import BLE
from voice import SpeechToText


def video_files():
    if not config.VIDEO_DIR.is_dir():
        raise RuntimeError(f"Video directory does not exist: {config.VIDEO_DIR}")

    return sorted(
        path.resolve()
        for path in config.VIDEO_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in config.VIDEO_EXTENSIONS
    )


def resolve_video(filename):
    root = config.VIDEO_DIR.resolve()
    path = (root / filename).resolve()

    if path.parent != root or not path.is_file():
        raise ValueError(f"Video not found in video directory: {filename}")
    if path.suffix.lower() not in config.VIDEO_EXTENSIONS:
        raise ValueError(f"Unsupported video format: {filename}")

    return path


def on_ble_write(value, _options):
    global videos
    try:

        command = bytes(value).decode(
            "utf-8"
        ).strip()

        if not command:
            raise ValueError("Empty command")

        parts = command.split(maxsplit=1)

        action = parts[0].lower()
        argument = parts[1].strip() if len(parts) > 1 else ""

        if action == "play":

            if not argument:
                raise ValueError("Filename missing")

            if argument.isdigit():
                index = int(argument)
                if index >= 0 and index <= len(videos):
                    player.play_file(videos[index])
                else:
                    raise ValueError("Video index out of range")
            else:
                player.play_file(resolve_video(argument))

        elif action == "pause":
            player.pause()

        elif action == "resume":
            player.resume()

        elif action == "stop":
            player.stop()

        elif action == "next":
            player.next()

        elif action == "previous":
            player.previous()

        elif action == "volume":

            if not argument:
                raise ValueError("Volume missing")

            player.volume(argument)

        elif action == "mute":
            player.mute()

        elif action == "status":
            player.status()

        else:

            raise ValueError(
                "Unknown command"
            )

        print(
            f"BLE command handled: {command}",
            flush=True
        )

    except (
        UnicodeDecodeError,
        ValueError,
        OSError,
        RuntimeError
    ) as error:

        print(
            f"BLE command rejected: {error}",
            flush=True
        )

def apply_negative_speech_corrections(text):
    corrections = {}
    for incorrect, corrected in config.NEGATIVE_SPEECH_CORRECTIONS.items():
        # incorrect = normalize_speech_text(incorrect)
        # corrected = normalize_speech_text(corrected)
        if not incorrect or not corrected:
            raise ValueError("Speech corrections must have non-empty phrases")
        corrections[incorrect] = corrected

    if not corrections:
        return text

    alternatives = sorted(
        corrections,
        key=lambda phrase: (len(phrase.split()), len(phrase)),
        reverse=True
    )
    pattern = re.compile(
        r"(?<![a-z0-9])(?:"
        + "|".join(
            r"\s+".join(re.escape(word) for word in phrase.split())
            for phrase in alternatives
        )
        + r")(?![a-z0-9])"
    )

    return pattern.sub(
        lambda match: corrections[" ".join(match.group(0).split())],
        text
    )

def normalize_command(text):
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def parse_command(text):
    text = apply_negative_speech_corrections(normalize_command(text))
    text = re.sub(r"^(play|open|start)\s+", "", text)
    text = re.sub(r"\s+mp4$", "", text)

    for video in video_files():
        if normalize_command(video.stem) == text:
            return video

    return None

def execute_command(text, status_queue=None):
    print("\nRecognized speech:", text)

    video = parse_command(text)
    if video is None:
        print("Command not recognized or incomplete.")
        return

    if player is None:
        raise RuntimeError("VLC player has not been initialized")

    player.play_file(video)

player = None
videos = video_files()

def main():
    global player
    global videos
    if config.VIDEO_LOOPER:
        vlc.loop_dir(config.VIDEO_DIR)
        return

    player = vlc.VLCPlayer()

    if not videos:
        raise RuntimeError(
            f"No video files found in video directory: {config.VIDEO_DIR}"
        )

    try:
        player.set_videos(videos)
        player.play_list(videos)
        player.play_file(videos[0])

        # Keep the existing BLE/voice startup code here.
    finally:
        player.close()
    
    try:
        if config.RUN_BLE:
            ble = BLE(
                config.DEVICE_NAME,
                config.SERVICE_UUID,
                config.COMMAND_UUID,
                on_ble_write,
            )
            ble.publish()

        if config.RUN_VOICE:
            SpeechToText(None, execute_command).run()
        
    finally:
        player.close()

if __name__ == "__main__":
    main()
