"""Offline STT (Vosk) from the USB speakerphone, and TTS via espeak-ng."""
import json
import queue
import subprocess
from typing import Optional


class Speaker:
    def say(self, text: str):
        subprocess.run(["espeak-ng", "-s", "150", text], check=False)


class ConsoleSpeaker:
    def say(self, text: str):
        print(f"[bot] {text}")


class Listener:
    def __init__(self, model_path: str = "models/vosk-model-small-en-us-0.15", rate: int = 16000):
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model
        self.sd, self.rate = sd, rate
        self.rec = KaldiRecognizer(Model(model_path), rate)

    def listen(self, timeout: float = 8.0) -> Optional[str]:
        """Block until one utterance is finalized or timeout. Returns text or None."""
        import time
        q: "queue.Queue[bytes]" = queue.Queue()
        end = time.time() + timeout
        with self.sd.RawInputStream(samplerate=self.rate, blocksize=4000, dtype="int16",
                                   channels=1, callback=lambda d, *_: q.put(bytes(d))):
            while time.time() < end:
                try:
                    data = q.get(timeout=0.5)
                except queue.Empty:
                    continue
                if self.rec.AcceptWaveform(data):
                    text = json.loads(self.rec.Result()).get("text", "").strip()
                    if text:
                        return text
        return None


class ConsoleListener:
    def listen(self, timeout: float = 8.0) -> Optional[str]:
        return input("you> ").strip() or None
