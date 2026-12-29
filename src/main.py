import logging
import signal
import threading

import config
from commands import Commands
from player import Player, get_video_files

log = logging.getLogger("main")


def run_voice(callback, stop):
    try:
        from voice import SpeechToText  # loaded only when needed
        SpeechToText(callback).run(stop)
    except Exception:
        log.exception("Voice control failed; video keeps playing")


def main():
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    videos = get_video_files(config.VIDEO_DIR)
    if not videos:
        raise SystemExit(f"No video files found in {config.VIDEO_DIR}")

    stop = threading.Event()
    ble = None
    voice_thread = None

    def shutdown(*_):
        stop.set()
        if ble is not None:
            ble.stop()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    player = Player(videos, loop_all=config.VIDEO_LOOPER)
    try:
        controls_on = not config.VIDEO_LOOPER
        commands = Commands(player)

        if controls_on and config.RUN_VOICE:
            voice_thread = threading.Thread(
                target=run_voice, args=(commands.handle_voice, stop), daemon=True
            )
            voice_thread.start()

        if controls_on and config.RUN_BLE:
            from ble import BLE
            ble = BLE(
                config.DEVICE_NAME,
                config.SERVICE_UUID,
                config.COMMAND_UUID,
                commands.handle_ble,
            )
            if not stop.is_set():
                ble.publish()  # blocks until ble.stop()
        else:
            stop.wait()
    finally:
        stop.set()
        if voice_thread is not None:
            voice_thread.join(timeout=5)
        player.close()


if __name__ == "__main__":
    main()