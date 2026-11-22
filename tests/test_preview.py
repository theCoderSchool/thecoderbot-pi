import numpy as np

from thecoderbot.preview import GREEN, YELLOW, render_preview, save_atomic
from thecoderbot.qr import QRScanner
from thecoderbot.qrshow import make_qr_image


def _frame_with_qr(text="hello"):
    img = np.full((480, 640, 3), 255, np.uint8)
    qr = np.array(make_qr_image(text, 200))[:, :, ::-1]
    img[100:300, 100:300] = qr
    return img


def test_scanner_reports_corners_and_text():
    s = QRScanner()
    assert s.scan(_frame_with_qr("hello")) == "hello"
    assert s.last_points is not None and s.last_points.shape == (4, 2)
    assert s.scan(np.zeros((480, 640, 3), np.uint8)) is None
    assert s.last_points is None


def test_preview_size_message_strip_and_outline():
    f = _frame_with_qr()
    pts = np.array([[100, 100], [300, 100], [300, 300], [100, 300]])
    img = render_preview(f, (320, 240), "Scan the student QR code", pts, decoded=True)
    assert img.size == (320, 240)
    px = np.array(img)
    assert (px[-3, 2] == 0).all()                       # strip is black behind the text
    assert any(tuple(p) == GREEN for p in px.reshape(-1, 3))  # outline drawn
    img2 = render_preview(f, (320, 240), "x", pts, decoded=False)
    assert any(tuple(p) == YELLOW for p in np.array(img2).reshape(-1, 3))


def test_preview_is_mirrored():
    f = np.zeros((480, 640, 3), np.uint8)
    f[:, :100] = (0, 0, 255)  # red (BGR) on the camera's left edge
    px = np.array(render_preview(f, (320, 240), "m"))
    assert px[50, 310][0] > 200 and px[50, 5][0] < 50  # shows on the RIGHT after mirroring


def test_alert_draws_an_amber_bar_across_the_top_only_when_given():
    f = np.zeros((480, 640, 3), np.uint8)
    plain = np.array(render_preview(f, (320, 240), "m"))
    alert = np.array(render_preview(f, (320, 240), "m", alert="I can't turn any further!"))
    assert tuple(alert[2, 315]) == (255, 170, 0)                  # bar colour, far right where there is no text
    assert tuple(plain[2, 315]) != (255, 170, 0)
    assert (alert[40:100] == plain[40:100]).all()                 # the picture below the bar is untouched


def test_save_atomic(tmp_path):
    img = render_preview(_frame_with_qr(), (320, 240), "m")
    p = tmp_path / "d" / "p.png"
    save_atomic(img, str(p))
    assert p.exists() and not (tmp_path / "d" / "p.png.tmp.png").exists()


def test_two_line_message_gets_a_taller_strip():
    f = _frame_with_qr()
    one = np.array(render_preview(f, (320, 240), "Scan the student QR code"))
    two = np.array(render_preview(f, (320, 240), "Palo Alto, CA\nScan the student QR code"))
    assert two.shape == (240, 320, 3)
    assert (two[-45, 2] == 0).all()        # second line's strip reaches this high
    assert not (one[-45, 2] == 0).all()    # the single-line strip does not


def test_face_square_is_mirrored_and_message_is_optional():
    from thecoderbot.preview import FACE
    f = np.zeros((480, 640, 3), np.uint8)
    img = render_preview(f, (320, 240), "", None, False, face=(0, 100, 100, 100))  # face at camera's left edge
    px = np.array(img)
    assert tuple(px[150, 319 - 1]) == FACE or tuple(px[150, 318]) == FACE or any(tuple(p) == FACE for p in px[150, 270:])
    assert not any(tuple(p) == FACE for p in px[150, :150])   # nothing drawn on the left after mirroring
    assert (px[-3, 2] == 0).all()                              # (no strip when message is empty: just the black frame)


def test_eyes_screen_moods_blink_and_title():
    from thecoderbot.preview import blink_amount, render_eyes
    shots = {m: np.array(render_eyes((320, 240), "Hi Ada, ask me anything!", m, 1.0)) for m in
             ("listening", "thinking", "speaking", "idle")}
    assert all(s.shape == (240, 320, 3) for s in shots.values())
    assert len({s.tobytes() for s in shots.values()}) == 4        # each mood looks different
    assert (shots["listening"][5:40] > 200).any()                 # title text is drawn at the top
    think = [np.array(render_eyes((320, 240), "Hi", "thinking", tt)) for tt in (0.0, 0.5, 1.0, 1.5)]
    assert (think[0][215:240] > 120).any()                       # the word "Thinking" is there even with no dots lit
    assert len({x.tobytes() for x in think}) >= 3                # the dots change over time (they blink)
    assert blink_amount(0.08) == 1.0 and blink_amount(1.0) == 0.0  # mid-blink shut, otherwise open
    open_eyes = np.array(render_eyes((320, 240), "Hi", "listening", 1.0))
    shut_eyes = np.array(render_eyes((320, 240), "Hi", "listening", 0.08))
    assert (open_eyes != shut_eyes).any()
    long_title = render_eyes((320, 240), "Hi Bartholomew-Alexander, " * 4, "idle", 0.0, "Brain not working. Ask your manager")
    assert long_title.size == (320, 240)                          # long text is cut, not crashed
