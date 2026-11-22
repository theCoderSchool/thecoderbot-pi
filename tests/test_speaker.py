import os
import subprocess

from thecoderbot.speech import Speaker, resolve_output

APLAY_L = """**** List of PLAYBACK Hardware Devices ****
card 0: vc4hdmi0 [vc4-hdmi-0], device 0: MAI PCM i2s-hifi-0 [MAI PCM i2s-hifi-0]
card 3: Audio [USB Audio], device 0: USB Audio [USB Audio]
"""


class FakeVoice:
    def __init__(self, fail=False):
        self.fail, self.texts = fail, []

    def synthesize_wav(self, text, wav):
        if self.fail:
            raise RuntimeError("boom")
        self.texts.append(text)
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(22050)
        wav.writeframes(b"\0\0" * 10)


def _speaker(monkeypatch, tmp_path, voice=None, output="", calls=None):
    calls = calls if calls is not None else []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=APLAY_L if cmd[:2] == ["aplay", "-l"] else "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(Speaker, "_load_voice", staticmethod(lambda path: voice))
    f = tmp_path / "v.onnx"; f.write_bytes(b"x")
    return Speaker(str(f) if voice is not None else "", output), calls


def test_resolve_output():
    assert resolve_output("") == ""
    assert resolve_output("plughw:3,0") == "plughw:3,0"
    assert resolve_output("default") == "default"
    assert resolve_output("usb", APLAY_L) == "plughw:3,0"
    assert resolve_output("hdmi", APLAY_L) == "plughw:0,0"
    assert resolve_output("nonesuch", APLAY_L) == ""


def test_no_voice_uses_espeak(monkeypatch, tmp_path):
    sp, calls = _speaker(monkeypatch, tmp_path)
    sp.say("hi")
    assert calls == [["espeak-ng", "-s", "150", "hi"]]


def test_missing_voice_file_uses_espeak(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    Speaker("/nope/voice.onnx").say("hi")
    assert calls[0][0] == "espeak-ng"


def test_piper_plays_on_chosen_card_and_cleans_up(monkeypatch, tmp_path):
    v = FakeVoice()
    sp, calls = _speaker(monkeypatch, tmp_path, v, output="usb")
    sp.say("hello\nthere")
    assert v.texts == ["hello there"]
    play = calls[-1]
    assert play[:4] == ["aplay", "-q", "-D", "plughw:3,0"]
    assert not os.path.exists(play[-1])


def test_piper_default_output_has_no_device_flag(monkeypatch, tmp_path):
    sp, calls = _speaker(monkeypatch, tmp_path, FakeVoice())
    sp.say("hi")
    assert "-D" not in calls[-1]


def test_piper_failure_falls_back_to_espeak(monkeypatch, tmp_path):
    sp, calls = _speaker(monkeypatch, tmp_path, FakeVoice(fail=True))
    sp.say("hi")
    assert calls[-1][0] == "espeak-ng"


def test_voice_load_failure_falls_back(monkeypatch, tmp_path):
    def boom(path): raise ImportError("no piper")
    monkeypatch.setattr(Speaker, "_load_voice", staticmethod(boom))
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    f = tmp_path / "v.onnx"; f.write_bytes(b"x")
    Speaker(str(f)).say("hi")
    assert calls[0][0] == "espeak-ng"
