import logging
import re

import config
from player import get_video_files

log = logging.getLogger(__name__)

NUMBER_WORDS = {
    word: str(number)
    for number, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve "
        "thirteen fourteen fifteen sixteen seventeen eighteen nineteen "
        "twenty".split()
    )
}


def normalize(text):
    """Applied to both speech and filenames, so the two always compare fairly."""
    text = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    corrections = sorted(
        config.NEGATIVE_SPEECH_CORRECTIONS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    for wrong, right in corrections:
        text = re.sub(rf"\b{re.escape(wrong)}\b", right, text)
    return " ".join(NUMBER_WORDS.get(word, word) for word in text.split())


def resolve_video(filename):
    root = config.VIDEO_DIR.resolve()
    path = (root / filename).resolve()
    if path.parent != root or not path.is_file():
        raise ValueError(f"Video not found: {filename}")
    if path.suffix.lower() not in config.VIDEO_EXTENSIONS:
        raise ValueError(f"Unsupported video format: {filename}")
    return path


class Commands:
    def __init__(self, player):
        self.player = player
        self.simple = {
            "pause": player.pause,
            "resume": player.resume,
            "stop": player.stop,
            "next": player.next,
            "previous": player.previous,
            "mute": player.mute,
            "unmute": player.unmute,
        }

    def handle_ble(self, value, _options=None):
        try:
            command = bytes(value).decode("utf-8").strip()
            if not command:
                raise ValueError("Empty command")
            self._run_ble(command)
            log.info("BLE command handled: %s", command)
        except (ValueError, OSError, RuntimeError) as error:
            log.warning("BLE command rejected: %s", error)

    def _run_ble(self, command):
        action, _, argument = command.partition(" ")
        action, argument = action.lower(), argument.strip()

        if action in self.simple:
            self.simple[action]()
        elif action == "status":
            log.info("Status: %s", self.player.status())
        elif action == "volume":
            if not argument:
                raise ValueError("Volume missing")
            self.player.volume(argument)
        elif action == "play":
            if not argument:
                raise ValueError("Filename missing")
            if argument.isdecimal():
                self.player.play_index(int(argument))
            else:
                self.player.play(resolve_video(argument))
        else:
            raise ValueError(f"Unknown command: {action}")

    def handle_voice(self, text):
        try:
            spoken = normalize(text)
            name = re.sub(r"^(play|open|start) ", "", spoken)
            name = re.sub(r" mp4$", "", name)

            for video in get_video_files(config.VIDEO_DIR):
                if normalize(video.stem) == name:
                    self.player.play(video)
                    log.info("Voice: playing %s", video.name)
                    return

            action = re.sub(r" video$", "", spoken)
            if action == "play":
                action = "resume"
            if action in self.simple:
                self.simple[action]()
                log.info("Voice: %s", action)
            else:
                log.info("Voice: no match for %r", text)
        except (ValueError, OSError, RuntimeError) as error:
            log.warning("Voice command failed: %s", error)