class Servo:
    def __init__(self, gpio: int):
        from gpiozero import AngularServo
        from gpiozero.pins.pigpio import PiGPIOFactory
        self.s = AngularServo(gpio, min_angle=-90, max_angle=90,
                              min_pulse_width=0.0005, max_pulse_width=0.0024,
                              pin_factory=PiGPIOFactory())
        self.set(90)

    def set(self, angle: float):
        self.s.angle = max(-90, min(90, angle - 90))

    def close(self):
        self.s.detach()


class NullServo:
    def set(self, angle): pass
    def close(self): pass
