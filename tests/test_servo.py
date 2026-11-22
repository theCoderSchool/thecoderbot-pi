import time

from thecoderbot.servo import Servo


class Fake:
    def __init__(self):
        self.angles, self.detached = [], 0

    @property
    def angle(self):
        return self.angles[-1]

    @angle.setter
    def angle(self, v):
        self.angles.append(v)

    def detach(self):
        self.detached += 1


def test_glides_in_small_steps_and_clamps():
    f = Fake()
    s = Servo(17, device=f, settle=10, speed=1000, tick=0.01)  # max 10 degrees per tick
    s.set(500)  # clamps to 180
    time.sleep(0.4)
    s.close()
    assert f.angles[0] == 0 and abs(f.angles[-1] - 90) < 0.5
    steps = [b - a for a, b in zip(f.angles, f.angles[1:])]
    assert steps and all(0 < d <= 10.001 for d in steps)  # never a single big jump


def test_small_changes_are_ignored():
    f = Fake()
    s = Servo(17, device=f, settle=10, tick=0.01)
    s.set(90.3)
    time.sleep(0.1)
    s.close()
    assert f.angles == [0]


def test_pulses_stop_after_settle():
    f = Fake()
    s = Servo(17, device=f, settle=0.05, tick=0.01)
    time.sleep(0.3)
    assert f.detached == 1
    s.close()


def test_moving_again_postpones_release():
    f = Fake()
    s = Servo(17, device=f, settle=0.15, speed=100, tick=0.01)
    for a in (100, 110, 120):
        s.set(a); time.sleep(0.05)
    assert f.detached == 0
    time.sleep(0.8)
    assert f.detached >= 1
    s.close()


def test_hardware_pwm_pulse_widths(monkeypatch):
    import sys
    import types

    class FakePWM:
        def __init__(self, pwm_channel, hz, chip):
            self.args, self.duties, self.stopped = (pwm_channel, hz, chip), [], False

        def start(self, d): self.duties.append(d)
        def change_duty_cycle(self, d): self.duties.append(d)
        def stop(self): self.stopped = True

    mod = types.ModuleType("rpi_hardware_pwm")
    mod.HardwarePWM = FakePWM
    monkeypatch.setitem(sys.modules, "rpi_hardware_pwm", mod)
    from thecoderbot.servo import HardwarePwmServo, make_device
    d = make_device(12)
    assert isinstance(d, HardwarePwmServo) and d.pwm.args == (0, 50, 0)
    d.angle = -90; d.angle = 0; d.angle = 90
    # 0.5 ms, 1.45 ms, 2.4 ms out of a 20 ms period
    assert [round(x, 3) for x in d.pwm.duties[1:]] == [2.5, 7.25, 12.0]
    assert round(d.pwm.duties[0], 3) == 7.25  # starts centred
    d.detach(); assert not d.pwm.stopped      # keeps holding
    d.close(); assert d.pwm.stopped
