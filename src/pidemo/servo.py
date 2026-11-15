import threading
import time

MIN_PULSE, MAX_PULSE = 0.0005, 0.0024  # seconds: pulse width at 0 and 180 degrees


class HardwarePwmServo:
    """SG90 on a hardware PWM pin (GPIO12 = channel 0, GPIO13 = channel 1). The Pi's PWM block
    times the pulses, so there is no jitter. Same interface as gpiozero's AngularServo (angle -90..90)."""

    def __init__(self, gpio: int, chip: int = 0):
        from rpi_hardware_pwm import HardwarePWM
        self.pwm = HardwarePWM(pwm_channel=gpio - 12, hz=50, chip=chip)
        self._started = False
        self.angle = 0

    @property
    def angle(self):
        return self._angle

    @angle.setter
    def angle(self, v):
        self._angle = max(-90.0, min(90.0, v))
        pulse = MIN_PULSE + (self._angle + 90) / 180 * (MAX_PULSE - MIN_PULSE)
        duty = pulse / 0.020 * 100  # percent of the 20 ms period
        if self._started:
            self.pwm.change_duty_cycle(duty)
        else:
            self.pwm.start(duty)
            self._started = True

    def detach(self):
        pass  # stable hardware pulses: keep holding the position firmly

    def close(self):
        if self._started:
            self.pwm.stop()
            self._started = False


def pwm_chip() -> int:
    """Which /sys/class/pwm/pwmchipN holds GPIO12/13. Pi 4 and earlier: 0. Pi 5 (RP1): 2."""
    try:
        with open("/proc/device-tree/model", "rb") as f:
            if b"Raspberry Pi 5" in f.read():
                return 2
    except OSError:
        pass
    return 0


def make_device(gpio: int, chip: int | None = None):
    """Hardware PWM on GPIO12/13 when it works, otherwise gpiozero's software-timed pulses."""
    if gpio in (12, 13):
        chip = pwm_chip() if chip is None else chip
        try:
            return HardwarePwmServo(gpio, chip)
        except Exception as e:
            print(f"[servo] hardware PWM not available on pwmchip{chip} ({type(e).__name__}: {e}); "
                  "using software pulses. Check `ls /sys/class/pwm` shows a pwmchip, that "
                  "/boot/firmware/config.txt has dtoverlay=pwm,pin=12,func=4 (then reboot), "
                  "and that rpi-hardware-pwm is installed. See docs/HARDWARE.md.")
    from gpiozero import AngularServo
    return AngularServo(gpio, min_angle=-90, max_angle=90,
                        min_pulse_width=MIN_PULSE, max_pulse_width=MAX_PULSE)  # default pin factory: lgpio on current Pi OS


class Servo:
    """Pan servo. `set()` only picks a target; a background thread glides the horn toward it
    at `speed` degrees/second, so the head moves smoothly instead of snapping to each new
    face position. Software-timed pulses jitter when the Pi is busy, so pulses are only sent
    while moving: after `settle` seconds at rest they are switched off (the geared SG90 holds
    its position on its own)."""

    def __init__(self, gpio: int, device=None, settle: float = 0.6, speed: float = 90.0,
                 tick: float = 0.03):
        if device is None:
            device = make_device(gpio)
        self.s, self.settle, self.tick = device, settle, tick
        self.max_step = speed * tick
        self._cur = self._target = 90.0
        self._attached, self._last_move = True, time.monotonic()
        self._lock, self._stop = threading.Lock(), threading.Event()
        self.s.angle = 0  # centre, written directly
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set(self, angle: float):
        with self._lock:
            self._target = max(0.0, min(180.0, angle))

    def _run(self):
        while not self._stop.wait(self.tick):
            with self._lock:
                diff = self._target - self._cur
                if abs(diff) >= 0.5:
                    self._cur += max(-self.max_step, min(self.max_step, diff))
                    self.s.angle = self._cur - 90
                    self._attached, self._last_move = True, time.monotonic()
                elif self._attached and time.monotonic() - self._last_move > self.settle:
                    self.s.detach()  # stop sending pulses; the horn stays where it is
                    self._attached = False

    def close(self):
        self._stop.set()
        self._thread.join(timeout=1)
        with self._lock:
            self.s.detach()
        if hasattr(self.s, "close"):
            self.s.close()


class NullServo:
    def set(self, angle): pass
    def close(self): pass
