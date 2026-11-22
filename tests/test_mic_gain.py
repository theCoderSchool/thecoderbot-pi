import struct

from thecoderbot.speech import apply_gain


def pcm(*vals):
    return struct.pack(f"<{len(vals)}h", *vals)


def test_gain_one_is_unchanged():
    d = pcm(1, -2, 300)
    assert apply_gain(d, 1.0) is d


def test_gain_scales_samples():
    assert apply_gain(pcm(100, -200), 3.0) == pcm(300, -600)


def test_gain_clips_instead_of_wrapping():
    assert apply_gain(pcm(20000, -20000), 3.0) == pcm(32767, -32768)


def test_resample_same_rate_unchanged():
    from thecoderbot.speech import resample
    d = pcm(1, 2, 3)
    assert resample(d, 16000, 16000) is d


def test_resample_whole_ratio_averages():
    from thecoderbot.speech import resample
    assert resample(pcm(3, 6, 9, 30, 30, 30), 48000, 16000) == pcm(6, 30)


def test_resample_odd_ratio_changes_length():
    from thecoderbot.speech import resample
    out = resample(pcm(*range(441)), 44100, 16000)
    assert len(out) // 2 == 160


def test_find_input_device_prefers_hint_then_usb():
    from thecoderbot.speech import find_input_device

    class SD:
        def query_devices(self):
            return [{"name": "bcm2835 Headphones", "max_input_channels": 0},
                    {"name": "Nuroum Speaker A05U: USB Audio", "max_input_channels": 1}]
    assert find_input_device(SD()) == 1
    assert find_input_device(SD(), "A05U") == 1
    assert find_input_device(SD(), "nothing") == 1
