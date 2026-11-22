from types import SimpleNamespace

from thecoderbot.llm import Chat, build_system
from thecoderbot.pike13 import Student, parse_guid
from thecoderbot.tracker import PanController, PredictivePanController, pick_face


def test_parse_guid():
    g = "e0a0ad6e-f95a-4d57-8f21-83d24795c600"
    assert parse_guid(g) == g
    assert parse_guid("https://x.pike13.com/?c=" + g.upper()) == g
    assert parse_guid("12345") is None
    assert parse_guid("") is None


def test_pan_moves_toward_face():
    p = PanController()
    a0 = p.angle
    p.update((500, 0, 100, 100), 640)  # face right of center
    assert p.angle != a0
    p2 = PanController()
    p2.update((270, 0, 100, 100), 640)  # centered -> deadband
    assert p2.angle == 90


def test_pan_clamped():
    now = [0.0]
    p = PanController(clock=lambda: now[0])
    for _ in range(500):
        now[0] += 1
        p.update((600, 0, 40, 40), 640)
    assert p.min_angle <= p.angle <= p.max_angle


def test_fixed_camera_settles_and_stays_put():
    p = PanController(camera_on_head=False)
    seen = [p.update((500, 0, 100, 100), 640) for _ in range(60)]  # face stands still, right of centre
    assert abs(seen[-1] - 90) > 10                                 # head turned toward it
    assert len(set(seen[30:])) == 1                                # ...and then does not keep creeping


def test_fixed_camera_ignores_wobble_and_holds_when_face_lost():
    p = PanController(camera_on_head=False)
    p.update((270, 0, 100, 100), 640)
    a = p.angle
    for x in (268, 273, 271, 269):  # detector jitter of a few pixels
        p.update((x, 0, 100, 100), 640)
    assert p.angle == a
    p.update((500, 0, 100, 100), 640)
    b = p.angle
    assert p.update(None, 640) == b  # missed detection: hold still


def test_camera_on_head_moves_one_click_then_waits():
    now = [0.0]
    p = PanController(camera_on_head=True, max_click=4.0, clock=lambda: now[0])
    a1 = p.update((500, 0, 100, 100), 640)
    assert a1 == 86.0                                  # exactly one 4-degree click, toward the face
    assert p.update((500, 0, 100, 100), 640) == a1     # still waiting for the picture to catch up
    now[0] += 0.6
    assert p.update((500, 0, 100, 100), 640) == 82.0   # next click
    now[0] += 0.6
    assert p.update((270, 0, 100, 100), 640) == 82.0   # centred: stays


def test_far_off_face_gets_a_bigger_step_than_a_near_one():
    far = PanController(clock=lambda: 0.0).update((500, 0, 100, 100), 640)   # ~16 degrees off
    near = PanController(clock=lambda: 0.0).update((330, 0, 100, 100), 640)  # just outside the dead zone
    assert 90 - far == 10.0 and abs(90 - near - 4.0) < 0.2


def test_backwards_direction_corrects_itself():
    now = [0.0]
    p = PanController(auto_flip=True, clock=lambda: now[0])  # starts with the wrong direction for this "world"
    world = 70.0  # head angle that would centre the face
    for _ in range(120):
        now[0] += 0.6
        err = (world - p.angle) / 62  # mirror image of the usual case: a click the 'normal' way makes it worse
        p.update((int((0.5 + err) * 640 - 50), 0, 100, 100), 640)
    assert p.flips == 1 and abs(p.angle - world) < 6


def test_walking_away_does_not_flip_the_direction_by_default():
    now = [0.0]
    p = PanController(clock=lambda: now[0])
    for i in range(12):  # the face keeps drifting further off-centre while the head follows it
        now[0] += 0.6
        p.update((int((0.62 + 0.012 * i) * 640 - 50), 0, 100, 100), 640)
    assert p.flips == 0 and p.sign == -1


def test_pick_face_keeps_following_the_face_it_had():
    real, spare = (130, 0, 100, 100), (460, 0, 140, 140)     # the spare detection is larger
    assert pick_face([real, spare], None, 640) == spare       # nothing followed yet: largest wins
    assert pick_face([real, spare], 180, 640) == real         # was following the face near x=180
    assert pick_face([spare], 180, 640) == spare              # real face gone: take what there is
    assert pick_face([real, spare], 600, 640) == spare        # followed one was out near x=600
    assert pick_face([], 180, 640) is None


def test_pick_face_ignores_a_far_away_detection_when_the_followed_one_is_lost():
    far_a, far_b = (500, 0, 80, 80), (520, 0, 120, 120)
    assert pick_face([far_a, far_b], 100, 640) == far_b       # both far from x=100: just the largest


def test_pick_face_ignores_a_much_smaller_false_hit():
    real, speck = (500, 0, 170, 170), (180, 0, 69, 69)       # the 69px hit really happened on the Pi
    assert pick_face([speck], 200, 640, last_w=150) is None   # alone and tiny: not our face, hold still
    assert pick_face([speck, real], 200, 640, last_w=150) == real
    assert pick_face([speck], None, 640) == speck             # nothing followed yet: take what there is
    assert pick_face([(100, 0, 110, 110)], 150, 640, last_w=150) is not None   # a bit smaller is fine


def test_limit_hit_when_asked_to_turn_past_the_end_and_cleared_by_reset_or_centring():
    now = [0.0]
    p = PanController(min_angle=80, max_angle=100, max_click=10.0, clock=lambda: now[0])
    p.update((500, 0, 100, 100), 640)                  # face on the right: turns to 80, exactly the limit
    assert p.angle == 80 and not p.limit_hit
    now[0] += 0.6
    p.update((500, 0, 100, 100), 640)                  # wants 70, can only reach 80
    assert p.angle == 80 and p.limit_hit
    now[0] += 0.6
    p.update(None, 640)                                # face lost: banner stays until the head recentres
    assert p.limit_hit
    p.reset()
    assert p.angle == 90 and not p.limit_hit
    p.update((270, 0, 100, 100), 640)                  # centred face: nothing to complain about
    assert not p.limit_hit


def test_fixed_camera_limit_hit():
    p = PanController(camera_on_head=False, min_angle=80, max_angle=100)
    p.update((600, 0, 40, 100), 640)                   # far right: target way past 80
    assert p.limit_hit and p.angle == 80


def _predictive_run(world, seconds=3.0, model_lag=0.15, true_lag=0.15, fps=30, **kw):
    """Camera on the head: the picture shows the head where it was `true_lag` seconds ago."""
    now = [0.0]
    p = PredictivePanController(clock=lambda: now[0], lag=model_lag, **kw)
    cmds, out = [(0.0, p.angle)], []
    for _ in range(int(seconds * fps)):
        now[0] += 1 / fps
        seen = next((a for t, a in reversed(cmds) if t <= now[0] - true_lag), 90.0)
        err = (seen - world(now[0])) / 62
        p.update((int((0.5 + err) * 640 - 50), 0, 100, 100), 640)
        cmds.append((now[0], p.angle))
        out.append(p.angle)
    return p, out


def test_predictive_reaches_a_still_face_either_side_without_overshoot():
    for world in (70.0, 110.0):
        for true_lag in (0.08, 0.15, 0.25):  # the controller assumes 0.15: it must cope with being a bit off
            p, out = _predictive_run(lambda t: world, true_lag=true_lag)
            assert abs(out[-1] - world) < 3, (world, true_lag, out[-1])
            assert all(abs(a - world) < 3 for a in out[30:]), (world, true_lag)  # settled within a second, stays put
            assert not p.limit_hit


def test_predictive_follows_a_walking_face_closely_and_without_hunting():
    import math
    walk = lambda t: 90 + 30 * math.sin(2 * math.pi * t / 4)  # ~47 degrees/second at its fastest
    p, out = _predictive_run(walk, seconds=6)
    errs = [abs(a - walk(i / 30 + 1 / 30)) for i, a in enumerate(out)][45:]
    assert max(errs) < 8 and sum(errs) / len(errs) < 5
    reversals = sum(1 for i in range(2, len(out)) if (out[i] - out[i - 1]) * (out[i - 1] - out[i - 2]) < -0.5)
    assert reversals == 0


def test_predictive_copes_with_a_slow_loop_and_a_wrong_lag_guess():
    import math
    walk = lambda t: 90 + 30 * math.sin(2 * math.pi * t / 6)
    for fps in (5, 10, 30):  # the real loop can be as slow as ~5 face checks a second
        p, out = _predictive_run(walk, seconds=8, fps=fps)
        errs = [abs(a - walk(i / fps + 1 / fps)) for i, a in enumerate(out)][2 * fps:]
        assert sum(errs) / len(errs) < 3.5, (fps, sum(errs) / len(errs))
    for fps in (5, 10, 30):
        for true_lag in (0.25, 0.30):  # the Pi measured ~0.25 s; the controller assumes 0.15
            p, out = _predictive_run(lambda t: 70.0, seconds=4, fps=fps, true_lag=true_lag)
            assert all(abs(a - 70) < 4 for a in out[2 * fps:]), (fps, true_lag)  # settles, no hunting


def test_predictive_limit_hit_holds_at_the_end_and_reset_clears_it():
    p, out = _predictive_run(lambda t: 70.0, seconds=2, min_angle=80, max_angle=100)
    assert p.limit_hit and abs(out[-1] - 80) < 1.5
    assert p.update(None, 640) == p.angle and p.limit_hit    # face lost: banner stays until the head recentres
    p.reset()
    assert p.angle == 90 and not p.limit_hit and not p._hist


def test_predictive_fixed_camera_uses_the_plain_logic():
    a = PredictivePanController(camera_on_head=False)
    b = PanController(camera_on_head=False)
    for face in ((500, 0, 100, 100), (520, 0, 100, 100), None, (300, 0, 100, 100)):
        assert a.update(face, 640) == b.update(face, 640)


def test_slow_clicks_settle_without_overshoot():
    now = [0.0]
    p = PanController(clock=lambda: now[0])
    world, seen = 70.0, []
    for _ in range(80):
        now[0] += 0.6
        err = (p.angle - world) / 62
        seen.append(p.update((int((0.5 + err) * 640 - 50), 0, 100, 100), 640))
    assert min(seen) >= world - 6 and abs(seen[-1] - world) < 6 and p.flips == 0


def test_chat_history_and_prompt():
    calls = []

    class Fake:
        def generate(self, system, history):
            calls.append((system, list(history)))
            return "Hi!"

    c = Chat("", "m", "the Coder Bot", Student("Ada", None), client=Fake())
    assert c.ask("hello") == "Hi!" and len(c.history) == 2
    assert calls[0][1] == [{"role": "user", "content": "hello"}]
    assert "Ada" in build_system("the Coder Bot", Student("Ada", "Python 2 on Sat"))
    assert "Python 2 on Sat" in build_system("the Coder Bot", Student("Ada", "Python 2 on Sat"))


def test_class_time_is_conversational():
    from datetime import datetime, timezone
    from thecoderbot.pike13 import format_when, say_time
    la = "America/Los_Angeles"
    now = datetime(2030, 1, 5, 20, 0, tzinfo=timezone.utc)  # Sat Jan 5, noon in Los Angeles
    assert format_when("2030-01-06T01:00:00+00:00", now, la) == "today at 5pm"        # 5pm Sat local
    assert format_when("2030-01-06T20:30:00Z", now, la) == "tomorrow at 12:30pm"
    assert format_when("2030-01-09T00:00:00+00:00", now, la) == "on Tuesday at 4pm"
    assert format_when("2030-01-19T18:00:00+00:00", now, la) == "on Saturday, January 19 at 10am"
    assert format_when("2030-01-05T20:00:00Z", now, la) == "today at noon"
    # late evening UTC is still the same local day
    assert format_when("2030-01-06T07:30:00Z", now, la) == "today at 11:30pm"
    assert say_time(datetime(2030, 1, 1, 0, 5)) == "12:05am"


def test_prompt_file_is_editable(tmp_path):
    from thecoderbot.llm import build_system, load_prompt
    f = tmp_path / "p.txt"
    f.write_text("# a note\nHi {bot}, talk to {name}. {next_class} {place}{x}\nUse {curly} braces freely.\n")
    out = build_system("Robo", Student("Zoe", "Scratch on Mon"), place="Austin", prompt_path=f)
    assert out == ("Hi Robo, talk to Zoe. Their next class is Scratch on Mon. This school is in Austin.{x}\n"
                   "Use {curly} braces freely.")
    assert "a note" not in out
    f.write_text("# only notes\n")  # empty -> short built-in fallback, still names the student
    assert "Zoe" in build_system("Robo", Student("Zoe"), prompt_path=f)
    assert "Zoe" in build_system("Robo", Student("Zoe"), prompt_path=tmp_path / "missing.txt")
    assert "Code Coach" in load_prompt()  # the shipped bot_prompt.txt


def test_no_key_chat_raises_key_error():
    import pytest
    from thecoderbot.llm import Chat, LLMKeyError
    from thecoderbot.pike13 import Student
    c = Chat("", "m", "the Coder Bot", Student("Sam", None))
    with pytest.raises(LLMKeyError):
        c.ask("hi")


def test_key_problem_detection():
    from thecoderbot.llm import is_key_problem

    class E(Exception):
        code = 400
    assert is_key_problem(E("API key not valid. Please pass a valid API key."))
    class F(Exception):
        code = 403
    assert is_key_problem(F("denied"))
    assert not is_key_problem(Exception("connection reset"))


def test_gemini_search_tool_and_fallback():
    import sys, types as t
    from thecoderbot import llm
    seen = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            seen.append(config)
            if config.tools and fail[0]:
                raise RuntimeError("search not allowed")
            return t.SimpleNamespace(candidates=[], text=" ok ")

    fail = [False]
    g = llm.GeminiClient.__new__(llm.GeminiClient)
    g._client, g.model, g.search = t.SimpleNamespace(models=FakeModels()), "m", True
    h = [{"role": "user", "content": "weather?"}]
    assert g.generate("sys", h) == "ok" and seen[-1].tools and llm.NO_LOOKUP not in seen[-1].system_instruction
    fail[0] = True  # search errors -> retry without it, told it can't look things up
    assert g.generate("sys", h) == "ok" and not seen[-1].tools and llm.NO_LOOKUP in seen[-1].system_instruction
    g.search = False
    g.generate("sys", h)
    assert not seen[-1].tools


def test_one_on_one_is_spoken_not_read_literally():
    from thecoderbot.pike13 import format_class, spoken_name
    assert spoken_name("Python 1:1") == "Python one on one"
    assert spoken_name("1 : 1 Coaching") == "one on one Coaching"
    assert spoken_name("Scratch 11:15") == "Scratch 11:15"   # times and other numbers untouched
    assert format_class("Robotics 1:1", "2026-11-23T17:00:00-08:00", tz="America/Los_Angeles").startswith("Robotics one on one ")
