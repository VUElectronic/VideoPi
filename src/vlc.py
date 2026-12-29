

import os
import socket
import subprocess
import threading
import time
from pathlib import Path

from config import VIDEO_DIR, VIDEO_EXTENSIONS

VLC_SOCKET = "/tmp/vlc_ble_rc.sock"




# --------------------------------------------------
# VLC PLAYER
# --------------------------------------------------

class VLCPlayer:

    def __init__(self):

        self.lock = threading.RLock()
        self.process = None
        self.socket = None
        self.closed = False
        self.all_videos = []
        self.playlist_videos = []

        self.start_vlc()

    def start_vlc(self):

        with self.lock:

            if self.process and self.process.poll() is None:
                return

            try:
                os.unlink(VLC_SOCKET)
            except FileNotFoundError:
                pass

            self.socket = None

            self.process = subprocess.Popen(
                [
                    "cvlc",
                    "--fullscreen",
                    "--no-video-title-show",
                    "--no-osd",
                    "--extraintf=oldrc",
                    "--rc-fake-tty",
                    f"--rc-unix={VLC_SOCKET}",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            sock = socket.socket(
                socket.AF_UNIX,
                socket.SOCK_STREAM
            )

            for _ in range(100):

                if self.process.poll() is not None:
                    sock.close()
                    raise RuntimeError("VLC exited during startup")

                try:
                    sock.connect(VLC_SOCKET)
                    self.socket = sock
                    return

                except (FileNotFoundError, ConnectionRefusedError):
                    time.sleep(0.1)

            sock.close()

            self.process.terminate()

            raise RuntimeError("VLC socket connection timeout")

    def send(self, command):

        with self.lock:

            if self.closed:
                raise RuntimeError("VLC player is closed")

            if not self.process or self.process.poll() is not None:
                raise RuntimeError("VLC is not running")

            if not self.socket:
                raise RuntimeError("VLC socket unavailable")

            try:
                self.socket.sendall(
                    (command + "\n").encode("utf-8")
                )

            except OSError:

                try:
                    self.socket.close()
                except OSError:
                    pass

                self.socket = None

                raise RuntimeError("VLC socket communication failed")
    
    def _replace_playlist(self, paths, *, loop):
        videos = [Path(path).resolve() for path in paths]

        for video in videos:
            if not video.is_file():
                raise FileNotFoundError(f"Video not found: {video}")

        with self.lock:
            self.send("repeat off")
            self.send("loop off")
            self.send("clear")
            self.playlist_videos = []

            for video in videos:
                self.send(f"add {video.as_uri()}")
                self.playlist_videos.append(video)

            if videos and loop:
                self.send("loop on")


    def set_videos(self, paths):
        videos = [Path(path).resolve() for path in paths]

        for video in videos:
            if not video.is_file():
                raise FileNotFoundError(f"Video not found: {video}")

        self.all_videos = videos


    def play_file(self, path):
        video = Path(path).resolve()
        if not video.is_file():
            raise FileNotFoundError(f"Video not found: {video}")

        with self.lock:
            if video not in self.playlist_videos:
                # Append without clearing the currently playing video.
                self.send(f"add {video.as_uri()}")
                self.playlist_videos.append(video)

            index = self.playlist_videos.index(video)
            self.send("loop off")
            self.send("repeat on")
            self.send(f"goto {index + 1}")


    def load_list(self, paths):
        # Plays exactly these videos once, in the supplied order.
        self._replace_playlist(paths, loop=False)


    def play_all(self):
        if not self.all_videos:
            raise RuntimeError("No videos are available to play")

        # Plays the full library repeatedly.
        self._replace_playlist(self.all_videos, loop=True)
    def pause(self):
        self.send("pause")

    def resume(self):
        self.send("play")

    def stop(self):
        self.send("stop")

    def next(self):
        self.send("next")

    def previous(self):
        self.send("prev")

    def volume(self, value):

        value = int(value)

        if not 0 <= value <= 100:
            raise ValueError("Volume must be 0-100")

        self.send(f"volume {value}")

    def mute(self):
        self.send("volume 0")

    def status(self):
        self.send("status")

    def close(self):

        with self.lock:

            if self.closed:
                return

            self.closed = True

            if self.socket:

                try:
                    self.socket.sendall(b"quit\n")
                except OSError:
                    pass

                try:
                    self.socket.close()
                except OSError:
                    pass

                self.socket = None

            if self.process:

                try:
                    self.process.wait(timeout=5)

                except subprocess.TimeoutExpired:

                    self.process.terminate()

                    try:
                        self.process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait()

                self.process = None

            try:
                os.unlink(VLC_SOCKET)
            except FileNotFoundError:
                pass

def get_video_files(video_dir):
    if not video_dir.is_dir():
        raise RuntimeError(f"Video directory does not exist: {video_dir}")

    return sorted(
        path.resolve()
        for path in video_dir.iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    )

# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def loop_dir(dir):

    videos = get_video_files(dir)

    if not videos:
        raise RuntimeError(f"No videos found in: {dir}")

    player = VLCPlayer()
    player.set_videos(videos)
    player.play_all()



if __name__ == "__main__":
    loop_dir(VIDEO_DIR)
