"""Offline STT (Vosk) from the USB speakerphone, and offline TTS (Piper, falling back to espeak-ng)."""
import json
import os
import queue
import re
import subprocess
import tempfile
import wave
from typing import Optional


def resolve_output(spec: str, aplay_list: str = "") -> str:
    """Turn AUDIO_OUTPUT into an ALSA device for `aplay -D`. Blank = system default (returns "").
    A raw ALSA name ("plughw:3,0", "default", "hw:...") passes through; anything else is matched,
    case-insensitively, against the card names in `aplay -l` and becomes "plughw:<card>,0"."""
    spec = spec.strip()
    if not spec:
        return ""
    if ":" in spec and not spec.lower().startswith("card") or spec == "default":
        return spec
    if not aplay_list:
        try:
            aplay_list = subprocess.run(["aplay", "-l"], capture_output=True, text=True, check=False).stdout
        except OSError:
            return ""
    for line in aplay_list.splitlines():
        m = re.match(r"card (\d+):", line)
        if m and spec.lower() in line.lower():
            return f"plughw:{m.group(1)},0"
    print(f"[speech] No sound card matching '{spec}'; using the default output")
    return ""


class Speaker:
    """Speaks with Piper (natural neural voice, kept loaded in memory) when its voice model is
    installed, else espeak-ng. `audio_output` picks the speaker (see resolve_output)."""

    def __init__(self, piper_voice: str = "", audio_output: str = ""):
        self.audio_output = audio_output
        self._voice = None
        if piper_voice and not os.path.isfile(piper_voice):
            print(f"[speech] Piper voice not found at {piper_voice}; using espeak-ng")
        elif piper_voice:
            try:
                self._voice = self._load_voice(piper_voice)
            except Exception as e:  # missing package, bad model file...
                print(f"[speech] Piper unavailable ({e}); using espeak-ng")

    @staticmethod
    def _load_voice(path: str):
        from piper import PiperVoice
        return PiperVoice.load(path)

    def _aplay(self, *args: str) -> list:
        dev = resolve_output(self.audio_output)  # looked up each time, so a re-plugged card still works
        return ["aplay", "-q", *(["-D", dev] if dev else []), *args]

    def say(self, text: str, on_start=None):
        """Speak `text`. `on_start()` is called once, just before the sound begins (after Piper has
        finished synthesizing), so the screen can keep saying 'Thinking...' through the silent gap."""
        text = " ".join(text.split())
        fired = []

        def start():
            if on_start and not fired:
                fired.append(1)
                on_start()
        if text and self._voice is not None and self._say_piper(text, start):
            return
        start()
        self._say_espeak(text)

    def _say_piper(self, text: str, on_start=lambda: None) -> bool:
        """Synthesize with the loaded voice to a temp WAV and play it. False on any failure (caller falls back)."""
        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            with wave.open(path, "wb") as w:
                self._voice.synthesize_wav(text, w)
            on_start()
            return subprocess.run(self._aplay(path), check=False).returncode == 0
        except Exception as e:
            print(f"[speech] Piper failed ({e}); using espeak-ng")
            return False
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def _say_espeak(self, text: str):
        if resolve_output(self.audio_output):
            e = subprocess.Popen(["espeak-ng", "-s", "150", "--stdout", text], stdout=subprocess.PIPE)
            subprocess.run(self._aplay("-"), stdin=e.stdout, check=False)
            e.wait()
        else:
            subprocess.run(["espeak-ng", "-s", "150", text], check=False)


class ConsoleSpeaker:
    def say(self, text: str, on_start=None):
        if on_start:
            on_start()
        print(f"[bot] {text}")


def apply_gain(data: bytes, gain: float) -> bytes:
    """Scale 16-bit mono PCM by `gain`, clipping instead of wrapping around."""
    if gain == 1.0:
        return data
    import numpy as np
    a = np.frombuffer(data, dtype=np.int16).astype(np.int32)
    return np.clip(a * gain, -32768, 32767).astype(np.int16).tobytes()


def resample(data: bytes, src: int, dst: int) -> bytes:
    """Convert 16-bit mono PCM from `src` Hz to `dst` Hz (averaging for whole ratios, else interpolating)."""
    if src == dst:
        return data
    import numpy as np
    a = np.frombuffer(data, dtype=np.int16)
    if src % dst == 0:
        k = src // dst
        a = a[: len(a) // k * k]
        return a.reshape(-1, k).mean(axis=1).astype(np.int16).tobytes()
    n = int(len(a) * dst / src)
    x = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a)
    return x.astype(np.int16).tobytes()


def find_input_device(sd, hint: str = ""):
    """Index of the microphone: the first input matching `hint`, else the first USB input,
    else None (the system default, which has no microphone on a Pi without a USB one)."""
    devices = sd.query_devices()
    for want in ([hint] if hint else []) + ["usb"]:
        for i, d in enumerate(devices):
            if d["max_input_channels"] > 0 and want.lower() in d["name"].lower():
                return i
    return None


class Listener:
    def __init__(self, model_path: str = "models/vosk-model-small-en-us-0.15", rate: int = 16000,
                 gain: float = 1.0, device: str = ""):
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model
        self.sd, self.rate, self.gain = sd, rate, gain
        self.device = find_input_device(sd, device)
        # USB mics often can't record at 16 kHz directly: record at their own rate, convert for Vosk
        self.src_rate = int(sd.query_devices(self.device, "input")["default_samplerate"])
        self.rec = KaldiRecognizer(Model(model_path), rate)

    def listen(self, timeout: float = 8.0) -> Optional[str]:
        """Block until one utterance is finalized or timeout. Returns text or None."""
        import time
        q: "queue.Queue[bytes]" = queue.Queue()
        end = time.time() + timeout
        with self.sd.RawInputStream(samplerate=self.src_rate, device=self.device,
                                   blocksize=self.src_rate // 4, dtype="int16", channels=1,
                                   callback=lambda d, *_: q.put(
                                       apply_gain(resample(bytes(d), self.src_rate, self.rate), self.gain))):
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
