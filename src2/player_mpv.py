import json
import logging
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import config

log = logging.getLogger(__name__)

SOCKET_PATH = f"/tmp/video_player_{os.getuid()}.sock"
START_TIMEOUT = 15
RESTART_DELAY = 2
WARM_BYTES = 8 * 1024 * 1024


def get_video_files(video_dir):
    if not video_dir.is_dir():
        raise RuntimeError(f"Video directory does not exist: {video_dir}")
    return sorted(
        path.resolve()
        for path in video_dir.iterdir()
        if path.is_file() and path.suffix.lower() in config.VIDEO_EXTENSIONS
    )


def warm_cache(path):
    """Ask Linux to load the start of a file into RAM so it opens faster."""
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, WARM_BYTES, os.POSIX_FADV_WILLNEED)
        finally:
            os.close(fd)
    except OSError as error:
        log.warning("Could not pre-read %s: %s", path, error)


class Player:
    """One long-lived mpv process, controlled over its JSON socket."""

    def __init__(self, videos, loop_all=False):
        self._videos = [Path(video).resolve() for video in videos]
        self._loop_all = loop_all
        self._index = 0
        self._lock = threading.RLock()
        self._closing = threading.Event()
        self._process = None

        for video in self._videos:
            warm_cache(video)

        self._start()
        threading.Thread(target=self._watch, daemon=True).start()

    # ---------- process ----------

    def _start(self):
        Path(SOCKET_PATH).unlink(missing_ok=True)
        self._process = subprocess.Popen(
            [
                "mpv",
                "--no-config",
                "--fullscreen",
                "--idle=yes",
                "--force-window=yes",  # keep the window between files
                "--prefetch-playlist=yes",
                "--loop-playlist=inf",
                f"--loop-file={'no' if self._loop_all else 'inf'}",
                f"--playlist-start={self._index}",
                f"--hwdec={config.HWDEC}",
                "--no-osc",
                "--osd-level=0",
                "--cursor-autohide=always",
                "--no-input-default-bindings",
                "--input-terminal=no",
                "--msg-level=all=error",
                f"--input-ipc-server={SOCKET_PATH}",
                *config.MPV_EXTRA_ARGS,
                "--",
                *map(str, self._videos),
            ],
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )

        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise RuntimeError("mpv exited during startup")
            try:
                self._call("get_property", "mpv-version")
                return
            except RuntimeError:
                time.sleep(0.05)

        self._process.kill()
        raise RuntimeError("mpv did not become ready in time")

    def _watch(self):
        """Restart mpv if it ever dies."""
        while True:
            self._process.wait()
            if self._closing.wait(RESTART_DELAY):
                return
            log.error("mpv stopped unexpectedly, restarting")
            with self._lock:
                if self._closing.is_set():
                    return
                try:
                    self._start()
                except (RuntimeError, OSError) as error:
                    log.error("Restart failed: %s", error)

    def _call(self, *command):
        request = json.dumps({"command": command, "request_id": 1}) + "\n"
        with self._lock:
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                    sock.settimeout(3)
                    sock.connect(SOCKET_PATH)
                    sock.sendall(request.encode("utf-8"))
                    with sock.makefile(
                        "r", encoding="utf-8", errors="replace"
                    ) as replies:
                        for line in replies:
                            reply = json.loads(line)
                            if reply.get("request_id") == 1:
                                break
                        else:
                            raise RuntimeError("mpv closed the connection")
            except OSError as error:
                raise RuntimeError(f"mpv is not reachable: {error}") from error

        if reply.get("error") != "success":
            raise RuntimeError(f"mpv rejected {command[0]}: {reply.get('error')}")
        return reply.get("data")

    # ---------- controls ----------

    def _current(self):
        """Index of the video on screen, or None when stopped."""
        if self._call("get_property", "idle-active"):
            return None
        return self._call("get_property", "playlist-pos")

    def play_index(self, index):
        with self._lock:
            if not 0 <= index < len(self._videos):
                raise ValueError("Video index out of range")
            self._call("set_property", "pause", False)
            if self._current() == index:
                self._call("seek", 0, "absolute+exact")
            else:
                self._call("playlist-play-index", index)
            self._index = index

    def play(self, path):
        path = Path(path).resolve()
        with self._lock:
            if path not in self._videos:  # file added while running
                self._call("loadfile", str(path), "append")
                self._videos.append(path)
            self.play_index(self._videos.index(path))

    def _step(self, offset):
        with self._lock:
            current = self._current()
            if current is None:
                current = self._index
            self.play_index((current + offset) % len(self._videos))

    def next(self):
        self._step(1)

    def previous(self):
        self._step(-1)

    def pause(self):
        self._call("set_property", "pause", True)

    def resume(self):
        with self._lock:
            if self._current() is None:
                self.play_index(self._index)
            else:
                self._call("set_property", "pause", False)

    def stop(self):
        """Stop playback. The screen goes black on purpose here."""
        self._call("stop", "keep-playlist")

    def volume(self, value):
        value = int(value)
        if not 0 <= value <= 100:
            raise ValueError("Volume must be 0-100")
        self._call("set_property", "volume", value)

    def mute(self):
        self._call("set_property", "mute", True)

    def unmute(self):
        self._call("set_property", "mute", False)

    def status(self):
        with self._lock:
            current = self._current()
            return {
                "video": None if current is None else self._videos[current].name,
                "paused": self._call("get_property", "pause"),
                "volume": self._call("get_property", "volume"),
                "muted": self._call("get_property", "mute"),
            }

    def close(self):
        self._closing.set()
        with self._lock:
            try:
                self._call("quit")
            except RuntimeError:
                pass
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
            Path(SOCKET_PATH).unlink(missing_ok=True)