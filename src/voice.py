
import os

# Limit unnecessary numerical-library threads.
os.environ["OMP_NUM_THREADS"] = "4"
os.environ["OPENBLAS_NUM_THREADS"] = "1"


import time
import queue
import signal

from moonshine_voice import MicTranscriber, ModelArch

import config as config


# ============================================
# SHARED COMMAND STATE
# ============================================

last_command = None
last_command_time = 0

def publish_status(status_queue, message):
    if status_queue is not None:
        status_queue.put(message)


# ============================================
# SPEECH-TO-TEXT
# ============================================

class SpeechToText:
    def __init__(self, status_queue=None, command_callback=None):
        self.status_queue = status_queue
        self.command_callback = command_callback
        self.transcript_queue = queue.Queue()
        self.pending_command_words = []
        self.running = False
        self.mic = None
        self.command_session_deadline = None

    @staticmethod
    def get_model_arch():
        candidates = (
            "SMALL_STREAMING",
            "SmallStreaming",
            "small_streaming"
        )
        for name in candidates:
            if hasattr(ModelArch, name):
                return getattr(ModelArch, name)

        raise RuntimeError(
            "Small Streaming architecture not found. "
            f"Available: {dir(ModelArch)}"
        )

    def on_transcription(self, line):
        text = line.text.strip()
        if text:
            self.transcript_queue.put(text)

    def handle_transcription(self, text):
        if config.SHOW_TRANSCRIPT:
            print("\nRecognized speech:", text)

        if self.command_callback is not None:
            self.command_callback(text)
            
    @staticmethod
    def on_transcription_error(error):
        print("\nMoonshine error:", error)

    def load(self):
        print("\nLoading Moonshine Small Streaming...")
        self.mic = (
            MicTranscriber()
            .language(config.LANGUAGE)
            .model_arch(self.get_model_arch())
            .samplerate(config.MIC_SAMPLE_RATE)
            .channels(config.MIC_CHANNELS)
            .blocksize(1024)
            .update_interval(config.TRANSCRIPTION_INTERVAL)
            .options({
                "decode_incomplete_lines": False,
                "return_audio_data": False,
                "use_speculative_decoding": True,
                "keyterms": config.KEYTERMS,
                "keyterm_boost": config.KEYTERM_BOOST,
                "vad_threshold": config.VAD_THRESHOLD
            })
            .on_line(self.on_transcription)
            .on_error(self.on_transcription_error)
        )
        self.mic.load()
        print("Moonshine loaded successfully.")

    def shutdown(self, signum=None, frame=None):
        self.running = False

    def run(self):
        print("\n===================================")
        print("VOICE AUTOMATION")
        print("===================================")
        publish_status(self.status_queue, "Starting voice recognition...")

        self.running = True
        signal.signal(signal.SIGINT, self.shutdown)
        signal.signal(signal.SIGTERM, self.shutdown)

        try:
            self.load()
            self.mic.start()
            publish_status(self.status_queue, "Ready - listening for speech")
            print("\nSystem ready. Listening for speech...")

            while self.running:
                now = time.monotonic()
                if (
                    self.command_session_deadline is not None
                    and now >= self.command_session_deadline
                ):
                    self.pending_command_words.clear()
                    self.command_session_deadline = None
                    publish_status(
                        self.status_queue,
                        "Command session expired - listening for speech"
                    )
                    print("\nCommand session expired.")

                try:
                    text = self.transcript_queue.get(timeout=0.2)
                except queue.Empty:
                    continue

                self.handle_transcription(text)
        finally:
            print("\nShutting down...")
            if self.mic is not None:
                try:
                    self.mic.stop()
                finally:
                    self.mic.close()
            print("Application stopped.")


# ============================================
# MAIN
# ============================================
def execute_command(text):
    print("\nRecognized speech:", text)

def main():
    SpeechToText(None, execute_command).run()


if __name__ == "__main__":
    main()
