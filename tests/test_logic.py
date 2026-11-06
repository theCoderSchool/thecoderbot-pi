import numpy as np
from types import SimpleNamespace

from pidemo.llm import Chat, build_system
from pidemo.pike13 import Pike13Client, Student, parse_person_id
from pidemo.tracker import PanController


def test_parse_person_id():
    assert parse_person_id("12345") == 12345
    assert parse_person_id("pike13:99") == 99
    assert parse_person_id("https://x.pike13.com/people/777") == 777
    assert parse_person_id("hello") is None
    assert parse_person_id("") is None


class FakeHTTP:
    def get(self, url, **kw):
        body = ({"people": [{"first_name": "Ada"}]} if "people/" in url else
                {"visits": [{"start_at": "2030-01-05T17:00:00Z", "service_name": "Python 2"}]})
        return SimpleNamespace(status_code=200, json=lambda: body)


def test_get_student():
    s = Pike13Client("demo", "tok", session=FakeHTTP()).get_student(5)
    assert s.first_name == "Ada" and "Python 2" in s.next_session


def test_pan_moves_toward_face():
    p = PanController()
    a0 = p.angle
    p.update((500, 0, 100, 100), 640)  # face right of center
    assert p.angle != a0
    p2 = PanController()
    p2.update((270, 0, 100, 100), 640)  # centered -> deadband
    assert p2.angle == 90


def test_pan_clamped():
    p = PanController()
    for _ in range(500):
        p.update((600, 0, 40, 40), 640)
    assert p.min_angle <= p.angle <= p.max_angle


def test_chat_history():
    class C:
        class messages:
            @staticmethod
            def create(**kw):
                return SimpleNamespace(content=[SimpleNamespace(type="text", text="Hi!")])
    c = Chat("", "m", "Robo", Student(1, "Ada", None), client=C())
    assert c.ask("hello") == "Hi!" and len(c.history) == 2
    assert "Ada" in build_system("Robo", Student(1, "Ada", "X"))
