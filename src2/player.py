import logging
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import config

log = logging.getLogger(__name__)

SOCKET_PATH = f"/tmp/video_player_vlc_{os.getuid()}.sock"
START_TIMEOUT = 15
RESTART_DELAY = 2


def get_video_files(video_dir):
    if not video_dir.is_dir():
        raise RuntimeError(f"Video directory does not exist: {video_dir}")
    return sorted(
        path.resolve()
        for path in video_dir.iterdir()
        if path.is_file() and path.suffix.lower() in config.VIDEO_EXTENSIONS
    )


class Player:
    """One long-lived VLC process, controlled over its socket."""

    def __init__(self, videos, loop_all=False):
        self._videos = [Path(video).resolve() for video in videos]
        self._loop_all = loop_all
        self._index = 0
        self._paused = False
        self._stopped = False
        self._muted = False
        self._volume = 100
        self._lock = threading.RLock()
        self._closing = threading.Event()
        self._process = None
        self._socket = None

        self._start()
        threading.Thread(target=self._watch, daemon=True).start()

    # ---------- process ----------

    def _start(self):
        Path(SOCKET_PATH).unlink(missing_ok=True)

        if self._loop_all:
            loop_args = ["--loop"]
        else:
            # input-repeat rewinds the open file instead of reopening it
            loop_args = ["--repeat", "--input-repeat=65535"]

        self._process = subprocess.Popen(
            [
                "cvlc",
                "--quiet",
                "--fullscreen",
                "--no-video-title-show",
                "--no-osd",
                "--extraintf=oldrc",
                "--rc-fake-tty",
                f"--rc-unix={SOCKET_PATH}",
                *loop_args,
                *config.VLC_EXTRA_ARGS,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            start_new_session=True,
        )
        self._socket = self._connect()
        threading.Thread(
            target=self._drain, args=(self._socket,), daemon=True
        ).start()

        for video in self._videos:
            self._send(f"enqueue {video.as_uri()}")
        self._paused = False
        self._stopped = False
        self._send(f"goto {self._index + 1}")

    def _connect(self):
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise RuntimeError("VLC exited during startup")
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.connect(SOCKET_PATH)
                return sock
            except OSError:
                sock.close()
                time.sleep(0.1)
        self._process.kill()
        raise RuntimeError("VLC did not become ready in time")

    @staticmethod
    def _drain(sock):
        """Read and discard VLC's replies so its socket never fills up."""
        try:
            while sock.recv(4096):
                pass
        except OSError:
            pass

    def _watch(self):
        """Restart VLC if it ever dies."""
        while True:
            self._process.wait()
            if self._closing.wait(RESTART_DELAY):
                return
            log.error("VLC stopped unexpectedly, restarting")
            with self._lock:
                if self._closing.is_set():
                    return
                if self._socket is not None:
                    self._socket.close()
                    self._socket = None
                try:
                    self._start()
                except (RuntimeError, OSError) as error:
                    log.error("Restart failed: %s", error)

    def _send(self, command):
        with self._lock:
            if self._socket is None:
                raise RuntimeError("VLC is not running")
            try:
                self._socket.sendall((command + "\n").encode("utf-8"))
            except OSError as error:
                raise RuntimeError(f"VLC is not reachable: {error}") from error

    # ---------- controls ----------

    def _unpause(self):
        # VLC can refuse other commands while paused, so unpause first.
        if self._paused:
            self._send("pause")  # VLC's pause is a toggle
            self._paused = False
            time.sleep(0.2)

    def play_index(self, index):
        with self._lock:
            if not 0 <= index < len(self._videos):
                raise ValueError("Video index out of range")
            self._unpause()
            if index == self._index and not self._stopped:
                self._send("seek 0")
            else:
                self._send(f"goto {index + 1}")
            self._index = index
            self._stopped = False

    def play(self, path):
        path = Path(path).resolve()
        with self._lock:
            if path not in self._videos:  # file added while running
                self._send(f"enqueue {path.as_uri()}")
                self._videos.append(path)
            self.play_index(self._videos.index(path))

    def next(self):
        with self._lock:
            self.play_index((self._index + 1) % len(self._videos))

    def previous(self):
        with self._lock:
            self.play_index((self._index - 1) % len(self._videos))

    def pause(self):
        with self._lock:
            if not self._paused and not self._stopped:
                self._send("pause")
                self._paused = True

    def resume(self):
        with self._lock:
            if self._stopped:
                self.play_index(self._index)
            else:
                self._unpause()

    def stop(self):
        with self._lock:
            self._unpause()
            self._send("stop")
            self._stopped = True

    def _send_volume(self, percent):
        self._send(f"volume {round(percent * 256 / 100)}")  # 256 = 100%

    def volume(self, value):
        value = int(value)
        if not 0 <= value <= 100:
            raise ValueError("Volume must be 0-100")
        with self._lock:
            self._volume = value
            if not self._muted:
                self._send_volume(value)

    def mute(self):
        with self._lock:
            self._send_volume(0)
            self._muted = True

    def unmute(self):
        with self._lock:
            self._send_volume(self._volume)
            self._muted = False

    def status(self):
        """Last requested state; VLC itself is not queried."""
        with self._lock:
            return {
                "video": None if self._stopped else self._videos[self._index].name,
                "paused": self._paused,
                "volume": self._volume,
                "muted": self._muted,
            }

    def close(self):
        self._closing.set()
        with self._lock:
            try:
                self._send("quit")
            except RuntimeError:
                pass
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.terminate()
                try:
                    self._process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait()
            if self._socket is not None:
                self._socket.close()
                self._socket = None
            Path(SOCKET_PATH).unlink(missing_ok=True)