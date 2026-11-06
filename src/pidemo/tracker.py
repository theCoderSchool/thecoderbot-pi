"""Face detection and pan control. Pure logic is separated for testing."""
from typing import Optional, Tuple

import cv2


class FaceFinder:
    def __init__(self):
        self._c = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

    def largest_face(self, frame_bgr) -> Optional[Tuple[int, int, int, int]]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self._c.detectMultiScale(gray, 1.2, 5, minSize=(60, 60))
        if len(faces) == 0:
            return None
        return tuple(int(v) for v in max(faces, key=lambda f: f[2] * f[3]))


class PanController:
    """Proportional controller: face x-offset in frame -> servo angle (0..180, 90=center)."""

    def __init__(self, gain: float = 0.05, deadband: float = 0.06,
                 min_angle: float = 20, max_angle: float = 160, invert: bool = False):
        self.angle = 90.0
        self.gain, self.deadband = gain, deadband
        self.min_angle, self.max_angle = min_angle, max_angle
        self.sign = 1 if invert else -1

    def update(self, face, frame_width: int) -> float:
        if face is not None:
            x, _, w, _ = face
            err = ((x + w / 2) / frame_width) - 0.5  # -0.5..0.5
            if abs(err) > self.deadband:
                self.angle += self.sign * err * self.gain * 100
                self.angle = max(self.min_angle, min(self.max_angle, self.angle))
        return self.angle
