import threading
import time
from types import SimpleNamespace

from thecoderbot.tracker import FaceFollower, PanController, PredictivePanController

FRAME = SimpleNamespace(shape=(480, 640, 3))
RIGHT = (500, 0, 100, 100)  # a face right of centre: the head should turn that way


class FakeFinder:
    def __init__(self, boxes=(), gate=None, fail_first=False):
        self.boxes, self.gate, self.fail_first = list(boxes), gate, fail_first
        self.seen, self.resets, self.count = [], 0, 1

    def largest_face(self, frame):
        self.seen.append(frame)
        if self.gate is not None and len(self.seen) == 1:
            self.gate.wait(2)
        if self.fail_first and len(self.seen) == 1:
            raise ValueError("bad frame")
        return self.boxes.pop(0) if self.boxes else None

    def reset(self):
        self.resets += 1


class FakeServo:
    def __init__(self):
        self.sets = []

    def set(self, angle):
        self.sets.append(angle)


def _wait(cond, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


def _follower(finder, **kw):
    servo = FakeServo()
    pan = kw.pop("pan", None) or PanController(clock=lambda: 0.0)
    return FaceFollower(finder, pan, servo, **kw), servo, pan


def test_inline_mode_processes_each_frame_in_submit():
    f, servo, pan = _follower(FakeFinder([RIGHT]))
    assert f.face_box is None and f.last_face == 0.0
    f.submit(FRAME)                       # never started: runs right here
    assert f.face_box == RIGHT and f.last_face > 0
    assert servo.sets and servo.sets[-1] < 90 and servo.sets[-1] == pan.angle


def test_no_face_holds_the_head_and_clears_the_box():
    f, servo, pan = _follower(FakeFinder([RIGHT, None]), pan=PanController(clock=lambda: 0.0))
    f.submit(FRAME)
    angle = pan.angle
    f.submit(FRAME)
    assert f.face_box is None and pan.angle == angle and servo.sets[-1] == angle


def test_threaded_worker_processes_and_keeps_only_the_newest_waiting_frame():
    gate = threading.Event()
    finder = FakeFinder([RIGHT, RIGHT, RIGHT], gate=gate)
    f, servo, _ = _follower(finder)
    f.start()
    try:
        f1, f2, f3 = (SimpleNamespace(shape=(480, 640, 3), n=i) for i in (1, 2, 3))
        f.submit(f1)
        assert _wait(lambda: len(finder.seen) == 1)   # worker has f1 and is stuck inside the finder
        f.submit(f2)
        f.submit(f3)                                   # replaces f2: a frame nobody has looked at is stale
        gate.set()
        assert _wait(lambda: len(finder.seen) == 2 and len(servo.sets) == 2)
        assert [x.n for x in finder.seen] == [1, 3]
    finally:
        f.stop()


def test_worker_survives_a_frame_that_raises():
    logs = []
    finder = FakeFinder([RIGHT], fail_first=True)
    f, servo, _ = _follower(finder, log=logs.append)
    f.start()
    try:
        f.submit(FRAME)
        assert _wait(lambda: len(finder.seen) == 1 and any("error" in l for l in logs))
        f.submit(FRAME)                                # the thread is still alive and still working
        assert _wait(lambda: len(servo.sets) == 1)
    finally:
        f.stop()


def test_recenter_sends_the_head_back_forgets_the_face_and_reports_what_it_did():
    f, servo, pan = _follower(FakeFinder([RIGHT]))
    f.submit(FRAME)
    assert pan.angle != 90
    assert f.recenter() is True
    assert pan.angle == 90 and servo.sets[-1] == 90 and f.face_box is None and f.finder.resets == 1
    assert f.recenter() is False                       # already centred: nothing to move, but the face is forgotten
    assert f.finder.resets == 2 and servo.sets[-1] == 90
    assert f.recenter(force=True) is True


def test_debug_log_has_real_moves_and_the_check_rate():
    logs, t = [], [0.0]
    pan = PredictivePanController(clock=lambda: t[0])
    f, _, _ = _follower(FakeFinder([RIGHT] * 3), pan=pan, debug=True, log=logs.append, clock=lambda: t[0])
    for _ in range(3):
        t[0] += 2.0                                    # 3 frames over 6 s -> 0.5 checks/s
        f.submit(FRAME)
    assert any("head 90 ->" in l and "face 100px" in l for l in logs)
    assert any("face checks/s" in l for l in logs)


def test_frozen_head_still_watches_the_face_but_never_moves():
    f, servo, pan = _follower(FakeFinder([RIGHT, RIGHT, None]))
    f.freeze()
    f.submit(FRAME)
    assert f.face_box == RIGHT and f.last_face > 0   # still sees the student
    assert servo.sets == [] and pan.angle == 90.0    # but the head holds
    f.submit(FRAME)
    f.submit(FRAME)
    assert f.face_box is None and servo.sets == []   # walked away: the app can see that, head still held


def test_frozen_ignores_recentre_unless_forced_and_unfreeze_resumes():
    f, servo, pan = _follower(FakeFinder([RIGHT, RIGHT]))
    f.submit(FRAME)
    turned = pan.angle
    assert turned != 90.0
    f.freeze()
    assert f.recenter() is False and servo.sets[-1] == turned   # no swing back while held
    f.unfreeze()
    f.submit(FRAME)                                             # follows again
    assert servo.sets[-1] != 90
    f.freeze()
    assert f.recenter(force=True) is True and servo.sets[-1] == 90


def test_face_confirm_ignores_a_fleeting_false_hit_but_accepts_a_real_new_face():
    from thecoderbot.tracker import FaceConfirm
    c = FaceConfirm()
    W, t = 640, 0.0
    edge = (80, 100, 90, 90)                               # a "face" at the left edge, a couple of frames only
    assert c.check(edge, W, t, None) is None and c.pending == (1, 4, 125 / 640)
    assert c.check(edge, W, t + 0.1, None) is None
    assert c.check((300, 100, 90, 90), W, t + 0.2, None) is None   # elsewhere: starts over, not a 3rd sighting
    # a real person: seen 4 times in a row in the same place -> acted on at the 4th
    real = [(300, 100, 100, 100), (302, 100, 104, 104), (299, 101, 98, 98), (301, 100, 102, 102)]
    out = [c.check(b, W, 3.0 + i * 0.1, None) for i, b in enumerate(real)]
    assert out[:3] == [None, None, None] and out[3] == real[3] and c.pending is None


def test_face_confirm_followed_face_needs_no_confirming_but_a_far_jump_does():
    from thecoderbot.tracker import FaceConfirm
    c = FaceConfirm()
    W = 640
    here = (260, 100, 100, 100)                            # centre x 310
    assert c.check(here, W, 0.0, 305) == here              # still where the followed face was: straight through
    far = (20, 100, 100, 100)                              # centre x 70: far from 310
    assert c.check(far, W, 0.1, 310) is None               # one stray sighting at the edge: ignored
    assert c.check(far, W, 0.2, 310) is None
    assert c.check(far, W, 0.3, 310) == far                # still there on the 3rd: it is real (they walked over)
    assert c.check(here, W, 0.4, 310) == here and c.pending is None


def test_face_confirm_gives_up_on_stale_sightings():
    from thecoderbot.tracker import FaceConfirm
    c = FaceConfirm()
    b = (300, 100, 100, 100)
    for i in range(3):
        c.check(b, 640, i * 0.1, None)
    assert c.check(b, 640, 5.0, None) is None              # the 4th, but 5 s later: starts over
    assert c.pending[0] == 1


def test_finder_reset_keeps_a_new_face_being_confirmed():
    """recenter() resets the finder on every main-loop pass while nobody is there. That must not wipe the
    sightings counted so far, or a new face could never be confirmed (it broke following once)."""
    from thecoderbot.tracker import FaceConfirm, FaceFinder
    f = FaceFinder.__new__(FaceFinder)   # no camera model needed for this
    f._confirm, f._last_cx, f._last_w, f._last_t, f.pending = FaceConfirm(), None, None, 0.0, None
    box = (300, 100, 100, 100)
    out = []
    for i in range(4):
        out.append(f._confirm.check(box, 640, i * 0.1, f._last_cx))
        f.reset()                        # the app does this every pass
    assert out[:3] == [None, None, None] and out[3] == box


def test_a_spot_that_fools_the_head_once_is_ignored_afterwards():
    t = [100.0]
    f, servo, pan = _follower(FakeFinder([RIGHT, RIGHT, None, None, RIGHT]), clock=lambda: t[0])
    f.debug, f.log = True, lambda m: logged.append(m)
    logged = []
    f.submit(FRAME); t[0] += 0.1
    f.submit(FRAME); t[0] += 0.1          # "face" seen twice, the head turns toward it
    assert servo.sets and servo.sets[-1] != 90
    f.submit(FRAME); t[0] += 1.5          # ...and it is gone
    f.submit(FRAME); t[0] += 0.1          # lost for over a second: remembered as a false hit
    assert any("not a face" in m for m in logged)
    pan.reset(); servo.sets.clear()       # head back at centre, the same spot shows the same "face"
    f.submit(FRAME)
    assert f.face_box is None and servo.sets and servo.sets[-1] == 90   # ignored: the head stays put


def test_a_face_that_stays_is_not_remembered_as_false():
    t = [100.0]
    f, servo, pan = _follower(FakeFinder([RIGHT] * 40 + [None, None]), clock=lambda: t[0])
    for _ in range(40):
        f.submit(FRAME); t[0] += 0.1      # seen for 4 s: a person
    t[0] += 1.5
    f.submit(FRAME)
    assert f._bad == []
