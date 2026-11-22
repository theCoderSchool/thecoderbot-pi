"""Face detection and pan control. Pure logic is separated for testing."""
from typing import Optional, Tuple

import threading
import time
from collections import deque

import cv2


def pick_face(boxes, last_cx: Optional[float], frame_w: int, jump: float = 0.3,
              last_w: Optional[float] = None, min_ratio: float = 0.7):
    """Which detection to follow, or None.

    While a face is being followed (`last_cx`, `last_w` known), a detection much smaller than it
    (under `min_ratio` of its width) is a false hit on the background, not the same person: ignore it.
    Of the rest, pick the one near where the face was (within `jump` of the frame width) so the head
    does not swing between the real face and a larger spare; otherwise the largest."""
    if last_w is not None:
        boxes = [b for b in boxes if b[2] >= min_ratio * last_w]
    if not boxes:
        return None
    if last_cx is not None and len(boxes) > 1:
        near = min(boxes, key=lambda b: abs(b[0] + b[2] / 2 - last_cx))
        if abs(near[0] + near[2] / 2 - last_cx) < jump * frame_w:
            return near
    return max(boxes, key=lambda b: b[2] * b[3])


class FaceConfirm:
    """Act on a face only after seeing it several times in a row, in about the same place and size.

    A single odd detection (a poster, a plant, a shadow) used to yank the head toward the edge of the
    picture. Needed when nobody was being followed (a new face: `fresh` sightings) or when the face
    appears far from where the last one was (`jump` sightings). A face already being followed
    in about the same place needs no confirming."""

    def __init__(self, fresh: int = 4, jump: int = 3, near: float = 0.15, ratio: float = 1.6, window: float = 0.8):
        self.fresh, self.jump, self.near, self.ratio, self.window = fresh, jump, near, ratio, window
        self._cand = None   # [cx, w, sightings, last_seen]
        self.pending = None  # (sightings, needed, cx as a fraction of the width) while waiting, else None

    def reset(self):
        self._cand = self.pending = None

    def check(self, box, frame_w: int, now: float, last_cx: Optional[float], jump_frac: float = 0.3):
        """The box to act on, or None while it is still unconfirmed."""
        cx, w = box[0] + box[2] / 2, box[2]
        if last_cx is None:
            need = self.fresh
        elif abs(cx - last_cx) >= jump_frac * frame_w:
            need = self.jump
        else:
            self._cand = self.pending = None
            return box
        c = self._cand
        if (c and now - c[3] <= self.window and abs(cx - c[0]) < self.near * frame_w
                and 1 / self.ratio < w / c[1] < self.ratio):
            c[0], c[1], c[2], c[3] = cx, w, c[2] + 1, now
        else:
            c = self._cand = [cx, w, 1, now]
        if c[2] >= need:
            self._cand = self.pending = None
            return box
        self.pending = (c[2], need, cx / frame_w)
        return None


class FaceFinder:
    # Measured on the Pi with scripts/track_diag.py detect: 0.5 / 1.2 / 5 found the face in 77% of
    # frames (12 ms); 0.75 / 1.1 / 4 found it in 86% (32 ms, still ~30 fps) with no extra false hits.
    SCALE = 0.75
    SCALE_FACTOR = 1.1
    MIN_NEIGHBORS = 4
    MIN_FACE = 60  # smallest face, in camera pixels
    FORGET = 1.0        # seconds without a face before the next one is judged fresh, not by where the last was
    FORGET_SIZE = 10.0  # ...but its size is remembered longer, so a tiny false hit after a short dropout is still ignored

    def __init__(self, clock=time.monotonic):
        self._c = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.clock = clock
        self.count = 0          # detections in the last frame (debug: more than 1 means a spare)
        self._last_cx, self._last_w, self._last_t = None, None, 0.0
        self._confirm = FaceConfirm()
        self.pending = None     # (sightings, needed, position) while a new face is not yet confirmed (debug)

    def largest_face(self, frame_bgr) -> Optional[Tuple[int, int, int, int]]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, None, fx=self.SCALE, fy=self.SCALE)
        m = int(self.MIN_FACE * self.SCALE)
        faces = self._c.detectMultiScale(small, self.SCALE_FACTOR, self.MIN_NEIGHBORS, minSize=(m, m))
        boxes = [tuple(int(v / self.SCALE) for v in f) for f in faces]
        self.count = len(boxes)
        now = self.clock()
        age = now - self._last_t
        last_cx = self._last_cx if age < self.FORGET else None
        box = pick_face(boxes, last_cx, frame_bgr.shape[1],
                        last_w=self._last_w if age < self.FORGET_SIZE else None)
        if box:
            box = self._confirm.check(box, frame_bgr.shape[1], now, last_cx)
        self.pending = self._confirm.pending if box is None else None
        if box:
            self._last_cx, self._last_w, self._last_t = box[0] + box[2] / 2, box[2], now
        return box

    def reset(self):
        """Forget the face being followed (nobody there any more): the next one is judged fresh."""
        self._last_cx = self._last_w = None
        self._last_t = 0.0
        # NOT self._confirm.reset(): recenter() calls this every loop pass while nobody is there, which would
        # wipe the sightings counted so far and no new face could ever be confirmed (candidates expire by themselves)


class PanController:
    """Face position in the frame -> servo angle (0..180, 90 = centre).

    camera_on_head=False (camera fixed to the body): the head is pointed at the angle where the
    face is, which does not depend on where the head already is, so it settles and stays put.
    camera_on_head=True: the camera turns with the head, so turn one small click toward the face,
    wait for the picture to catch up, and repeat until it is centred.
    Either way the offset is smoothed, tiny moves are ignored, and each update is capped."""

    def __init__(self, gain: float = 0.04, deadband: float = 0.08, smoothing: float = 0.35,
                 max_step: float = 8.0, min_angle: float = 20, max_angle: float = 160,
                 invert: bool = False, camera_on_head: bool = True, fov: float = 62.0,
                 hold_degrees: float = 3.0, latency: float = 0.3, click: float = 4.0, max_click: float = 10.0,
                 auto_flip: bool = False, clock=time.monotonic):
        self.angle = 90.0
        self.gain, self.deadband, self.smoothing, self.max_step = gain, deadband, smoothing, max_step
        self.min_angle, self.max_angle = min_angle, max_angle
        self.sign = 1 if invert else -1
        self.camera_on_head, self.fov, self.hold = camera_on_head, fov, hold_degrees
        self._err, self.latency, self.clock, self._wait_until = None, latency, clock, 0.0
        self.click, self.max_click = click, max_click  # degrees per step when the camera is on the head: at least `click`, up to `max_click` when far off
        self.auto_flip = auto_flip  # off by default: a face walking away looks just like a backwards servo
        self.limit_hit = False  # True while the head is being asked to turn past min/max_angle (can't go further)
        self.flips = 0      # how often the turn direction was found to be backwards and flipped
        self._dir, self._run, self._run_start = 0, 0, 0.0

    def reset(self):
        self.angle, self._err, self._wait_until = 90.0, None, 0.0
        self._dir, self._run, self._run_start = 0, 0, 0.0
        self.limit_hit = False

    def update(self, face, frame_width: int) -> float:
        if face is None:
            self._err = None  # start fresh when a face comes back; until then hold still
            return self.angle
        if self.camera_on_head and self.clock() < self._wait_until:
            return self.angle  # the picture still shows the head before it moved; judging it would overshoot
        x, _, w, _ = face
        raw = ((x + w / 2) / frame_width) - 0.5  # -0.5..0.5
        self._err = raw if self._err is None else self._err + self.smoothing * (raw - self._err)
        if self.camera_on_head:
            if abs(self._err) > self.deadband:
                direction = self.sign * (1 if self._err > 0 else -1)
                if direction == self._dir:  # keep turning the same way, but is the face getting closer to centre?
                    self._run += 1
                    if self.auto_flip and self._run >= 5 and abs(self._err) > self._run_start + 0.03:
                        self.sign, self.flips = -self.sign, self.flips + 1  # no: the direction is backwards
                        direction, self._run, self._run_start = -direction, 0, abs(self._err)
                else:
                    self._run, self._run_start = 0, abs(self._err)
                self._dir = direction
                # one step toward the face (bigger when it is far off), then wait for the picture to show the result
                size = min(self.max_click, max(self.click, abs(self._err) * self.fov * 0.7))
                want = self.angle + direction * size
                self.angle = max(self.min_angle, min(self.max_angle, want))
                self.limit_hit = want != self.angle  # asked to go past the end of its range
                self._wait_until = self.clock() + self.latency
                self._err = None  # judge the next picture afresh
            else:
                self._dir, self._run = 0, 0  # centred
                self.limit_hit = False
        else:
            target = 90.0 + self.sign * self._err * self.fov
            wanted, target = target, max(self.min_angle, min(self.max_angle, target))
            self.limit_hit = wanted != target
            if abs(target - self.angle) > self.hold:  # ignore small wobble
                self.angle = target
        return self.angle


class PredictivePanController(PanController):
    """Smooth following for a camera on the turning head (TRACK_MODE=predictive).

    The step controller turns a click, waits for the picture to catch up, then looks again, so it
    can only act a couple of times a second. This one acts on every frame instead. The trick is
    that a frame shows the head where it WAS about `lag` seconds ago, so the face's real direction is
    (angle the head had when the frame was taken) + (offset of the face in the picture). Aiming
    at that, not at the offset alone, means the head does not over-correct while the picture is
    still catching up, and each update can move a fraction `follow` of the way there.

    `lag` is camera delay plus servo response (about 0.15 s on the Pi, see scripts/track_diag.py
    latency). Keep SERVO_SPEED high (200+) so the servo's glide does not add more delay.
    A fixed camera has no lag to compensate, so it uses the parent's logic."""

    MAX_FOLLOW = 0.7  # never take more than this share of the remaining turn in one update: with a slow loop
                      # a bigger share overshoots whenever `lag` is a little off (found by simulation)

    def __init__(self, lag: float = 0.15, follow: float = 0.5, **kw):
        kw.setdefault("hold_degrees", 1.5)   # an SG90 can't resolve less, and it stops tiny hunting
        kw.setdefault("smoothing", 0.5)      # light smoothing of the face position between frames
        super().__init__(**kw)
        self.lag, self.follow = lag, follow
        self._hist = deque(maxlen=120)       # (time, angle commanded): where the head was, and when
        self._est = None                     # smoothed absolute direction of the face, in head degrees
        self._last_t = None                  # when the last face update happened

    def reset(self):
        super().reset()
        self._hist.clear()
        self._est = self._last_t = None

    def _angle_at(self, t: float) -> float:
        for ts, a in reversed(self._hist):
            if ts <= t:
                return a
        return self._hist[0][1] if self._hist else self.angle

    def update(self, face, frame_width: int) -> float:
        if not self.camera_on_head:
            return super().update(face, frame_width)
        if face is None:
            self._est = self._last_t = None  # start fresh when a face comes back; until then hold still
            return self.angle
        now = self.clock()
        # `follow` and `smoothing` are per-frame fractions at 30 frames/s. The app can run much slower
        # (QR decoding and LCD drawing share the loop), so scale them by the real time between updates:
        # at 5 updates/s the same behaviour needs a bigger fraction per update.
        dt = 1 / 30 if self._last_t is None else min(max(now - self._last_t, 1e-3), 0.5)
        self._last_t = now
        follow = min(self.MAX_FOLLOW, 1 - (1 - self.follow) ** (dt * 30))
        smooth = 1 - (1 - self.smoothing) ** (dt * 30)
        x, _, w, _ = face
        raw = ((x + w / 2) / frame_width) - 0.5  # -0.5..0.5 in the picture
        direction = self._angle_at(now - self.lag) + self.sign * raw * self.fov
        self._est = direction if self._est is None else self._est + smooth * (direction - self._est)
        self.limit_hit = not (self.min_angle <= self._est <= self.max_angle)
        target = max(self.min_angle, min(self.max_angle, self._est))
        if abs(target - self.angle) > self.hold:
            self.angle += follow * (target - self.angle)
        self._hist.append((now, self.angle))
        return self.angle


class FaceFollower:
    """Face detection and head control, on a thread of their own (TRACK_THREADED=1).

    In the main loop every pass also decodes QR codes and redraws the LCD, so the face was only
    checked ~4 times a second (the detector alone manages ~29). Here the main loop just hands over
    each camera frame with submit(); the worker always takes the NEWEST one (older ones are dropped,
    never queued) so the head reacts to what the camera sees now. OpenCV releases the GIL, so this
    runs in parallel with the QR decoding on the Pi's other cores.

    Without start() (TRACK_THREADED=0) submit() processes the frame right there, as before."""

    def __init__(self, finder, pan, servo, debug: bool = False, clock=time.time, log=print):
        self.finder, self.pan, self.servo = finder, pan, servo
        self.debug, self.clock, self.log = debug, clock, log
        self.face_box = None   # the face found in the newest processed frame (None = no face)
        self.last_face = 0.0   # clock() when a face was last found
        self._lock = threading.Lock()      # guards pan / finder / servo hand-offs and the fields above
        self._cond = threading.Condition()
        self._frame, self._stop = None, False
        self._thread = None
        self._checks, self._rate_t = 0, clock()
        self._acq = None       # [when, direction] a face was first acted on, until it is lost
        self._bad = []         # [(direction, until)] places where a "face" turned out to be nothing
        self.frozen = False    # True: still look for the face (face_box, last_face) but never move the head

    BAD_SECONDS = 60.0   # how long a spot that produced a false face is ignored
    BAD_DEGREES = 8.0    # ...within this many degrees of it (seen from the room, not from the picture)
    SHORT_TRACK = 2.5    # a "face" that is gone within this long of the head turning to it was a false hit

    def _direction(self, box, width) -> float:
        """Where in the room a face is (degrees), not where it is in the picture, so a poster that sits at
        the left of the picture when the head is centred is recognised again at any head angle."""
        off = ((box[0] + box[2] / 2) / width - 0.5) * getattr(self.pan, "fov", 62.0)
        base = self.pan.angle if getattr(self.pan, "camera_on_head", True) else 90.0
        return base + getattr(self.pan, "sign", -1) * off

    def freeze(self):
        """Hold the head where it is (a student is talking to the bot). The face is still checked so the
        app can tell when they walk away."""
        self.frozen = True

    def unfreeze(self):
        self.frozen = False

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="face-follower", daemon=True)
            self._thread.start()

    def stop(self):
        with self._cond:
            self._stop = True
            self._cond.notify()
        if self._thread is not None:
            self._thread.join(timeout=1)

    def submit(self, frame):
        if self._thread is None:
            self.process(frame)
            return
        with self._cond:
            self._frame = frame  # replaces a frame the worker has not got to yet
            self._cond.notify()

    def _run(self):
        while True:
            with self._cond:
                while self._frame is None and not self._stop:
                    self._cond.wait(0.5)
                if self._stop:
                    return
                frame, self._frame = self._frame, None
            try:
                self.process(frame)
            except Exception as e:  # one bad frame must not stop the head following people
                self.log(f"[track] error: {type(e).__name__}: {e}")

    def process(self, frame):
        box = self.finder.largest_face(frame)
        width = frame.shape[1]
        with self._lock:
            now = self.clock()
            if box and not self.frozen:
                where = self._direction(box, width)
                self._bad = [b for b in self._bad if b[1] > now]
                if any(abs(where - d) < self.BAD_DEGREES for d, _ in self._bad):
                    box = None  # a spot that already fooled the head: not a person
                elif self._acq is None:
                    self._acq = [now, where]
            if box:
                self.last_face = now
            elif self._acq and now - self.last_face > 1.0:
                if self.last_face - self._acq[0] < self.SHORT_TRACK:  # gone almost at once: it was never a person
                    self._bad.append((self._acq[1], now + self.BAD_SECONDS))
                    if self.debug:
                        self.log(f"[track] that was not a face (gone within {self.SHORT_TRACK:.0f}s): "
                                 f"ignoring the spot at {self._acq[1]:.0f} degrees for {self.BAD_SECONDS:.0f}s")
                self._acq = None
            self.face_box = box
            if self.frozen:
                return
            pend = getattr(self.finder, "pending", None)
            if self.debug and pend and pend[0] == 1:  # a new sighting that has to repeat before the head moves
                self.log(f"[track] new face at {pend[2]:.2f} of width, waiting for {pend[1] - 1} more sightings before turning")
            before = self.pan.angle
            self.servo.set(self.pan.update(box, width))
            self._checks += 1
            if self.debug:
                if box and abs(self.pan.angle - before) >= 1.0:  # predictive nudges a little every frame: log real moves
                    self.log(f"[track {time.monotonic() % 1000:7.2f}s] face at {(box[0] + box[2] / 2) / width:.2f} of width -> "
                             f"head {before:.0f} -> {self.pan.angle:.0f}  (face {box[2]}px, "
                             f"{getattr(self.finder, 'count', 1)} detected, direction flipped {self.pan.flips}x)")
                if now - self._rate_t >= 5:
                    self.log(f"[track] {self._checks / (now - self._rate_t):.1f} face checks/s")
                    self._checks, self._rate_t = 0, now

    def recenter(self, force: bool = False) -> bool:
        """Nobody there: forget the face being followed and, if the head is off centre (or `force`),
        send it back to the middle. Returns True if the head was sent back. While frozen nothing moves
        unless `force`."""
        with self._lock:
            if self.frozen and not force:
                return False
            self.finder.reset()  # whoever shows up next is judged fresh (new person, maybe another size)
            if force or self.pan.angle != 90.0:
                self.pan.reset()
                self.servo.set(90)
                self.face_box = None
                return True
        return False

