"""Tracking diagnosis. Run on the Pi from ~/thecoderbot-pi:  .venv/bin/python scripts/track_diag.py [vision|latency|detect|both]

The LCD shows the live (mirrored) camera view with a box around any face the tracker finds, plus
on-screen directions for each test. Console output still has the numbers.

Splits "it doesn't track well" into measurable parts so you can tell which one is the weak link:

  vision   Camera + face detection only, servo untouched. Reports how many times a second the
           app gets a fresh face position, and how often the face is found. Sit still, facing the
           camera, ~1 m away. If the rate is under ~8/s, or the face is found <90% of frames, the
           tracking side is the bottleneck, not the servo.

  latency  Servo + camera only, no face detection. Jumps the horn 20 degrees and watches the
           picture: how long until the image starts to move, and how long until it stops. The
           camera must see something with detail (not a blank wall). If 'settled' is longer than
           TRACK_WAIT (0.3 s) the controller is judging frames while the head is still moving,
           which causes overshoot and hunting. If it is much shorter, TRACK_WAIT can come down.
"""
import statistics
import sys
import time

sys.path.insert(0, "src")
import cv2  # noqa: E402
import numpy as np  # noqa: E402

from thecoderbot.app import Camera  # noqa: E402
from thecoderbot.config import Config  # noqa: E402

cfg = Config.from_env()
mode = sys.argv[1] if len(sys.argv) > 1 else "both"
cam = Camera(False, cfg.camera_index)
for _ in range(10):  # let exposure settle
    cam.read()


def open_lcd():
    try:
        from thecoderbot.display import LcdDisplay
        return LcdDisplay()
    except Exception as e:  # no panel / not on the Pi: the console output still works
        print(f"(LCD unavailable, console only: {type(e).__name__}: {e})")
        return None


lcd = open_lcd()


def say(title, sub="", footer=""):
    """Full-screen text on the LCD (and the console)."""
    print(f"[screen] {title} | {sub}")
    if lcd:
        lcd.show(title, sub, footer)


def view(frame, msg, face=None):
    """Mirrored camera picture with a box round the face and a message strip, like the app's scan screen."""
    if lcd:
        lcd.show_frame(frame, msg, face=face)


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))]


def countdown(title, instruction, finder, seconds=4):
    """Live picture with the instructions first, so you can get into position before recording starts."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        f = cam.read()
        if f is None:
            continue
        box = finder.largest_face(f)
        view(f, f"{title}: starting in {max(1, int(end - time.monotonic() + 0.99))}\n{instruction}", box)


def vision(seconds=8):
    from thecoderbot.tracker import FaceFinder
    finder = FaceFinder()
    reads, detects, found, n = [], [], 0, 0
    print(f"\nVISION: {seconds}s, sit still facing the camera")
    countdown("Vision test", "Sit still, face the camera, about 1 m away", finder)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        t0 = time.monotonic()
        f = cam.read()
        t1 = time.monotonic()
        if f is None:
            continue
        box = finder.largest_face(f)
        t2 = time.monotonic()
        reads.append(t1 - t0)
        detects.append(t2 - t1)
        n += 1
        found += box is not None
        # LCD time is not counted in the timings above, so the numbers match the real app
        view(f, f"Sit still, face the camera  {max(0, end - time.monotonic()):.0f}s\n"
                f"{'FACE OK' if box else 'NO FACE - move/face camera'}  ({found * 100 // n}%)", box)
    loop = [a + b for a, b in zip(reads, detects)]
    rate = n / sum(loop)  # updates/s the app would get (display time excluded)
    say("Vision done", f"{rate:.0f} updates/s, face found {found * 100 // n}%")
    print(f"  frames: {n}  ->  {rate:.1f} face updates/s (excluding LCD drawing time)")
    print(f"  camera read : mean {statistics.mean(reads)*1000:.0f} ms, p95 {pct(reads, .95)*1000:.0f} ms")
    print(f"  face detect : mean {statistics.mean(detects)*1000:.0f} ms, p95 {pct(detects, .95)*1000:.0f} ms")
    print(f"  worst frame : {max(loop)*1000:.0f} ms")
    print(f"  face found  : {found / n * 100:.0f}% of frames")
    if rate < 8:
        print("  -> SLOW: vision is limiting you. Lower resolution, FaceFinder.SCALE, or detect every Nth frame.")
    elif found / n < 0.9:
        print("  -> Detection is dropping out (light / angle / distance). The head will stall when it loses the face.")
    else:
        print("  -> Vision looks fine.")


def motion(a, b):
    return float(np.mean(cv2.absdiff(a, b)))


def small_gray(frame):
    return cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (160, 120))


def run_trials(move, label, swing, trials=3):
    """Jump the head `swing` degrees with `move(angle)` (0..180, 90 = centre) and time the picture."""
    results = []
    for i in range(trials):
        start, end = (90 - swing / 2, 90 + swing / 2) if i % 2 == 0 else (90 + swing / 2, 90 - swing / 2)
        move(start)
        time.sleep(1.5)
        prev = small_gray(cam.read())
        noise = []
        t_end = time.monotonic() + 1.0  # baseline: how much the picture changes while nothing moves
        while time.monotonic() < t_end:
            cur = small_gray(cam.read())
            noise.append(motion(prev, cur))
            prev = cur
        thr = max(1.0, statistics.mean(noise) * 3 + 0.5)
        samples = []
        t0 = time.monotonic()
        move(end)
        while time.monotonic() - t0 < 2.0:
            cur = small_gray(cam.read())
            samples.append((time.monotonic() - t0, motion(prev, cur)))
            prev = cur
        moving = [t for t, m in samples if m > thr]
        if not moving:
            print(f"  {label} trial {i+1}: no picture movement seen (threshold {thr:.1f}). Is the camera on the head, "
                  "and is there detail in view?")
            continue
        first, last = moving[0], moving[-1]
        print(f"  {label} trial {i+1}: image starts moving {first*1000:.0f} ms after command, "
              f"settled {last*1000:.0f} ms ({len(samples) / 2.0:.0f} frames/s measured)")
        results.append((first, last))
    return results


def latency(trials=3):
    from thecoderbot.servo import Servo, make_device
    dev = make_device(cfg.servo_gpio)
    print(f"\nLATENCY: {type(dev).__name__}. Keep the camera view still and detailed.")
    # live picture so you can aim the camera at something with detail; the LCD is NOT redrawn during
    # the measurement itself (drawing would slow the frame rate and blur the timings)
    end_show = time.monotonic() + 5
    while time.monotonic() < end_show:
        f = cam.read()
        if f is not None:
            view(f, f"Servo test starts in {max(1, int(end_show - time.monotonic() + 0.99))}\n"
                    "Aim at something detailed. Keep still.")
    say("Servo test", "Head will jump 6 times. Stay out of view and keep still.")
    raw = app = []
    try:
        print("  A) servo alone (direct jump, 20 degrees):")
        raw = run_trials(lambda a: setattr(dev, "angle", a - 90), "raw", 20, trials)
        # B) exactly what the app does: Servo.set() glides at `speed` deg/s. 10 degrees = the biggest
        #    click the tracker ever sends (TRACK_MAX_STEP), so this is the worst case for TRACK_WAIT.
        print(f"  B) through Servo.set() as the app does (speed {cfg.servo_speed:.0f} deg/s, 10 degree click):")
        servo = Servo(cfg.servo_gpio, device=dev, speed=cfg.servo_speed)
        try:
            app = run_trials(servo.set, "app", 10, trials)
        finally:
            servo._stop.set()  # stop the glide thread but keep the device open for cleanup below
            servo._thread.join(timeout=1)
    finally:
        dev.angle = 0
        time.sleep(0.5)
        if hasattr(dev, "close"):
            dev.close()
    for name, res in (("servo alone", raw), ("app path", app)):
        if res:
            print(f"  {name}: mean settle {statistics.mean(r[1] for r in res)*1000:.0f} ms, "
                  f"worst {max(r[1] for r in res)*1000:.0f} ms")
    if app:
        worst = max(r[1] for r in app)
        say("Servo test done", f"App path settles in {worst*1000:.0f} ms (TRACK_WAIT {cfg.track_wait*1000:.0f})")
        need = worst + 0.05
        print(f"  TRACK_WAIT is {cfg.track_wait*1000:.0f} ms; the app path needs about {need*1000:.0f} ms (worst settle + 50 ms).")
        if need > cfg.track_wait + 0.03:
            print(f"  -> too short: the controller reads the picture mid-move. Try TRACK_WAIT={need:.2f} or raise SERVO_SPEED.")
        elif need < cfg.track_wait - 0.08:
            print(f"  -> could drop to ~{need:.2f} for faster following.")
        else:
            print("  -> TRACK_WAIT matches the real latency.")


def detect(step_seconds=3):
    """Record frames once, then run several detector settings over the SAME frames."""
    import os
    from thecoderbot.tracker import FaceFinder
    finder = FaceFinder()  # only for the live box on the LCD; the comparison below is separate
    steps = ("Look straight at the camera", "Slowly turn your head LEFT", "Slowly turn your head RIGHT")
    print(f"\nDETECT: recording {step_seconds * len(steps)}s. Sit alone in view; follow the instructions on the LCD.")
    countdown("Detect test", "Sit alone in view, ~1 m away", finder)
    frames = []
    t_start = time.monotonic()
    while time.monotonic() - t_start < step_seconds * len(steps):
        f = cam.read()
        if f is None:
            continue
        frames.append(f)
        elapsed = time.monotonic() - t_start
        box = finder.largest_face(f)
        view(f, f"{steps[int(elapsed // step_seconds)]}  ({step_seconds * len(steps) - elapsed:.0f}s)\n"
                f"{'FACE OK' if box else 'NO FACE - face the camera'}", box)
    say("Recorded", "Analysing... results on the console")
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    configs = [  # name, scale, scaleFactor, minNeighbors, equalize
        ("current (0.5, 1.2, 5)",         0.5,  1.2, 5, False),
        ("looser neighbours (0.5,1.2,3)", 0.5,  1.2, 3, False),
        ("finer steps (0.5, 1.1, 4)",     0.5,  1.1, 4, False),
        ("bigger image (0.75, 1.1, 4)",   0.75, 1.1, 4, False),
        ("equalized (0.5, 1.2, 4)",       0.5,  1.2, 4, True),
        ("bigger+equalized (0.75,1.1,4)", 0.75, 1.1, 4, True),
        ("full size+eq (1.0, 1.2, 4)",    1.0,  1.2, 4, True),
    ]
    print(f"  {len(frames)} frames. 'multi' = frames with 2+ detections (likely false positives, you're alone).")
    missed_dir = "diag_missed"
    saved = 0
    for name, scale, sf, mn, eq in configs:
        found = multi = 0
        t0 = time.monotonic()
        for idx, f in enumerate(frames):
            g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
            if scale != 1.0:
                g = cv2.resize(g, None, fx=scale, fy=scale)
            if eq:
                g = cv2.equalizeHist(g)
            faces = cascade.detectMultiScale(g, sf, mn, minSize=(int(60 * scale), int(60 * scale)))
            found += len(faces) > 0
            multi += len(faces) > 1
            if name.startswith("current") and len(faces) == 0 and saved < 5 and idx % 7 == 0:
                os.makedirs(missed_dir, exist_ok=True)
                cv2.imwrite(f"{missed_dir}/missed_{saved}.jpg", f)
                saved += 1
        ms = (time.monotonic() - t0) / len(frames) * 1000
        print(f"  {name:32s} found {found / len(frames) * 100:3.0f}%   multi {multi:3d}   {ms:4.0f} ms/frame")
    say("Detect done", "Results on the console")
    if saved:
        print(f"  Saved {saved} frames the current settings missed to ./{missed_dir}/ (look: tilt? blur? glare? too far?)")


if mode == "detect":
    detect()
if mode in ("vision", "both"):
    vision()
if mode in ("latency", "both"):
    latency()
