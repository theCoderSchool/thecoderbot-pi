"""Servo health check. Run on the Pi from ~/thecoderbot-pi:  .venv/bin/python scripts/servo_test.py

Watch the horn (take the head off if you like). Part 1: big moves, each held 1.5 s. A healthy
servo goes cleanly to each spot, holds still, and returns to the SAME spot. Part 2: 1-degree
steps. If it sits still for several steps and then lurches, the servo or its pulses can't
resolve 1 degree (normal for an SG90 on software-timed pulses). Part 3: how the Pi's power is."""
import subprocess
import sys
import time

sys.path.insert(0, "src")
from thecoderbot.config import Config  # noqa: E402

from thecoderbot.servo import make_device  # noqa: E402

s = make_device(Config.from_env().servo_gpio)  # hardware PWM when SERVO_GPIO=12 or 13
print("Using:", type(s).__name__)


def go(angle, hold=1.5):
    s.angle = angle - 90
    time.sleep(hold)


def throttled():
    try:
        return subprocess.check_output(["vcgencmd", "get_throttled"], text=True).strip()
    except Exception as e:
        return f"(vcgencmd unavailable: {e})"


if len(sys.argv) > 1 and sys.argv[1] == "range":
    # Slow sweep to find where the horn physically stops. Ctrl-C the moment it buzzes or strains:
    # pushing a servo into its end stop draws a lot of current and can strip the gears.
    try:
        print("Power before:", throttled())
        print("Holding the centre (90) for 4 s. Is the head pointing STRAIGHT AHEAD? If it is off to one side,")
        print("the horn is on the spline a tooth or two out; lift it off and refit it, or tell me how far off it is.")
        go(90, 4)
        print("Sweep: 5 degrees every 0.4 s. Note the angle where the horn STOPS moving or buzzes on each side")
        print("(Ctrl-C right away if it strains: pushing into an end stop can strip the gears).")
        print("  RIGHT side (angles going DOWN):")
        for a in range(90, 9, -5):
            print(f"  -> {a}")
            go(a, 0.4)
        go(90, 1.5)
        print("  LEFT side (angles going UP):")
        for a in range(90, 171, 5):
            print(f"  -> {a}")
            go(a, 0.4)
        go(90, 1)
        print("Power after:", throttled(), "  (0x0 = fine; anything else = the supply dipped, e.g. when the servo strained)")
    finally:
        s.angle = 0
        time.sleep(0.5)
    raise SystemExit

try:
    print("Power before:", throttled())
    print("\nPart 1: big moves (90, 96, 90, 84, 90, then 60, 90, 120, 90)")
    for a in (90, 96, 90, 84, 90, 60, 90, 120, 90):
        print(f"  -> {a}")
        go(a)
    print("  holding with pulses OFF for 3 s: the horn should not drift or buzz")
    s.detach()
    time.sleep(3)

    print("\nPart 2: 1-degree steps, 90 up to 100 and back, 0.6 s each")
    for a in list(range(90, 101)) + list(range(99, 89, -1)):
        print(f"  -> {a}")
        go(a, 0.6)
    s.detach()
    print("\nPower after:", throttled(), "  (0x0 = fine; anything else = the supply dipped)")
finally:
    s.detach()
