import hashlib
import os
import stat

import pytest

from thecoderbot.server import NeedsPairing, ServerClient, ServerError
from thecoderbot.state import DeviceState


class Resp:
    def __init__(self, code, body):
        self.status_code, self._b = code, body

    def json(self):
        if self._b is None:
            raise ValueError
        return self._b


class FakeHTTP:
    def __init__(self, *responses):
        self.queue, self.calls = list(responses), []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json))
        return self.queue.pop(0)


def client(tmp_path, *responses, **state):
    st = DeviceState(path=str(tmp_path / "s.json"), **state)
    http = FakeHTTP(*responses)
    return ServerClient("https://s/thecoderbot", st, session=http), st, http


def test_state_file_is_private_and_roundtrips(tmp_path):
    st = DeviceState(path=str(tmp_path / "d" / "s.json"), device_id="a", secret="b", google_key="c")
    st.save()
    assert stat.S_IMODE(os.stat(st.path).st_mode) == 0o600
    again = DeviceState.load(st.path)
    assert (again.device_id, again.secret, again.google_key) == ("a", "b", "c")


def test_register_sends_hash_not_secret(tmp_path):
    c, st, http = client(tmp_path, Resp(200, {"ok": True, "device_id": "d1"}))
    c.ensure_registered()
    sent = http.calls[0][1]["secret_hash"]
    assert sent == hashlib.sha256(st.secret.encode()).hexdigest() and st.secret not in str(http.calls)
    assert DeviceState.load(st.path).device_id == "d1"
    c.ensure_registered()  # already registered: no second call
    assert len(http.calls) == 1


def test_poll_saves_key_then_acks(tmp_path):
    c, st, http = client(tmp_path,
                         Resp(200, {"ok": True, "status": "paired", "google_key": "K"}),
                         Resp(200, {"ok": True, "status": "paired", "location": "x"}),
                         device_id="d", secret="s")
    r = c.poll()
    assert r["location"] == "x" and st.google_key == "K"
    assert http.calls[1][1].get("ack_key") == 1
    assert DeviceState.load(st.path).google_key == "K"


def test_lookup_variants(tmp_path):
    ok = {"ok": True, "found": True, "first_name": "Ada",
          "next_class": {"name": "Python 2", "start_at": "2030-01-05T17:00:00+00:00"}}
    c, *_ = client(tmp_path, Resp(200, ok), Resp(200, {"ok": True, "found": False}),
                   Resp(200, {"ok": True, "found": True, "first_name": "Bo", "next_class": None, "classes_checked": True}),
                   device_id="d", secret="s")
    s = c.lookup("x")
    assert s.first_name == "Ada" and s.next_session.startswith("Python 2 ") and " at " in s.next_session
    assert c.lookup("x") is None
    st = c.lookup("x")
    assert st.next_session is None and st.no_upcoming


@pytest.mark.parametrize("err", ["needs_pairing", "needs_reauth", "revoked"])
def test_lookup_needs_pairing(tmp_path, err):
    c, *_ = client(tmp_path, Resp(403, {"ok": False, "error": err}), device_id="d", secret="s")
    with pytest.raises(NeedsPairing) as e:
        c.lookup("x")
    assert e.value.reason == err


def test_errors(tmp_path):
    c, *_ = client(tmp_path, Resp(502, {"ok": False, "error": "pike13_error"}),
                   Resp(500, None), Resp(429, {"ok": False}), device_id="d", secret="s")
    for _ in range(3):
        with pytest.raises(ServerError):
            c.lookup("x")


def test_unknown_device_clears_state(tmp_path):
    c, st, _ = client(tmp_path, Resp(401, {"ok": False, "error": "bad_device"}), device_id="d", secret="s")
    with pytest.raises(NeedsPairing):
        c.poll()
    assert st.device_id == ""


def test_poll_can_report_key_status_without_the_key(tmp_path):
    c, st, http = client(tmp_path, Resp(200, {"ok": True, "status": "paired"}),
                         device_id="d", secret="s", google_key="THEKEYTHEKEYTHEKEY12345")
    c.poll(key_status="ok")
    url, payload = http.calls[0]
    assert payload == {"device_id": "d", "secret": "s", "key_status": "ok"}
    assert "THEKEY" not in str(payload)


def test_poll_saves_friendly_location_name(tmp_path):
    c, st, _ = client(tmp_path, Resp(200, {"ok": True, "status": "paired", "location": "paloalto",
                                           "location_name": "Palo Alto, CA"}), device_id="d", secret="s")
    c.poll()
    assert (st.location, st.location_name) == ("paloalto", "Palo Alto, CA")
    assert DeviceState.load(st.path).location_name == "Palo Alto, CA"
