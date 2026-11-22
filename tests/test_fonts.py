from thecoderbot.fonts import wrap_text


def m(s):  # fake measure: 10px per character
    return len(s) * 10


def test_wraps_on_word_boundaries():
    assert wrap_text("Hi Sam your next class is Python", m, 150) == ["Hi Sam your", "next class is", "Python"]


def test_short_text_is_one_line():
    assert wrap_text("Hello", m, 150) == ["Hello"]


def test_long_word_gets_its_own_line():
    assert wrap_text("a supercalifragilistic b", m, 100) == ["a", "supercalifragilistic", "b"]


def test_empty_text_has_no_lines():
    assert wrap_text("", m, 100) == []


def test_ellipsize_leaves_short_text_alone():
    from thecoderbot.fonts import ellipsize
    assert ellipsize("Location: palo", len, 20) == "Location: palo"


def test_ellipsize_shortens_to_fit():
    from thecoderbot.fonts import ellipsize
    out = ellipsize("Location: paloaltodowntown", len, 14)
    assert out.endswith("…") and len(out) <= 14 and out.startswith("Location: p")
