import os

# Must be set before the speech library loads.
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import logging
import queue
import threading
import time

from moonshine_voice import MicTranscriber, ModelArch

import config
from player import get_video_files

log = logging.getLogger(__name__)


class SpeechToText:
    def __init__(self, command_callback):
        self.command_callback = command_callback
        self.lines = queue.Queue()
        self.last_text = None
        self.last_time = 0.0

    def _on_line(self, line):
        text = line.text.strip()
        if text:
            self.lines.put(text)

    def _load(self):
        names = [
            video.stem.replace("_", " ").replace("-", " ")
            for video in get_video_files(config.VIDEO_DIR)
        ]
        keyterms = ", ".join([config.KEYTERMS, *names])
        log.info("Loading Moonshine %s...", config.MODEL_SIZE)
        mic = (
            MicTranscriber()
            .language(config.LANGUAGE)
            .model_arch(getattr(ModelArch, config.MODEL_SIZE))
            .samplerate(config.MIC_SAMPLE_RATE)
            .channels(config.MIC_CHANNELS)
            .blocksize(1024)
            .update_interval(config.TRANSCRIPTION_INTERVAL)
            .options({
                "decode_incomplete_lines": False,
                "return_audio_data": False,
                "use_speculative_decoding": True,
                "keyterms": keyterms,
                "keyterm_boost": config.KEYTERM_BOOST,
                "vad_threshold": config.VAD_THRESHOLD,
            })
            .on_line(self._on_line)
            .on_error(lambda error: log.error("Moonshine: %s", error))
        )
        if config.MIC_DEVICE is not None:
            mic = mic.device(config.MIC_DEVICE)
        mic.load()
        return mic

    def _is_repeat(self, text):
        now = time.monotonic()
        repeat = (
            text == self.last_text
            and now - self.last_time < config.COMMAND_COOLDOWN
        )
        self.last_text, self.last_time = text, now
        return repeat

    def run(self, stop):
        mic = self._load()
        try:
            mic.start()
            log.info("Listening for speech")
            while not stop.is_set():
                try:
                    text = self.lines.get(timeout=0.2)
                except queue.Empty:
                    continue
                if config.SHOW_TRANSCRIPT:
                    log.info("Heard: %s", text)
                if not self._is_repeat(text):
                    self.command_callback(text)
        finally:
            try:
                mic.stop()
            finally:
                mic.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        SpeechToText(lambda text: None).run(threading.Event())
    except KeyboardInterrupt:
        pass