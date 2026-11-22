from thecoderbot.app import KeyReporter
from thecoderbot.llm import check_key
from thecoderbot.server import ServerError


class R:
    def __init__(self, code):
        self.status_code = code


class HTTP:
    def __init__(self, code=None, exc=None):
        self.code, self.exc, self.calls = code, exc, []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, headers))
        if self.exc:
            raise self.exc
        return R(self.code)


def test_check_key_maps_google_answers():
    assert check_key("k" * 30, http=HTTP(200)) == "ok"
    for code in (400, 401, 403):
        assert check_key("k" * 30, http=HTTP(code)) == "rejected"
    for code in (429, 500, 503):
        assert check_key("k" * 30, http=HTTP(code)) == "unreachable"
    assert check_key("k" * 30, http=HTTP(exc=OSError("down"))) == "unreachable"


def test_check_key_sends_key_in_header_not_url():
    h = HTTP(200)
    check_key("SECRETSECRETSECRET1234", http=h)
    url, headers = h.calls[0]
    assert "SECRET" not in url and headers["x-goog-api-key"] == "SECRETSECRETSECRET1234"


class St:
    google_key = "K" * 30


class Srv:
    def __init__(self):
        self.state, self.sent = St(), []

    def poll(self, ack_key=False, key_status=None):
        self.sent.append(key_status)
        return {}


def test_reports_only_the_result_then_waits_a_day():
    srv, now = Srv(), [1000.0]
    r = KeyReporter(srv, check=lambda k: "ok", interval=100, clock=lambda: now[0])
    assert r.maybe_start(background=False) and srv.sent == ["ok"]
    now[0] += 50
    assert not r.maybe_start(background=False)          # not due yet
    now[0] += 60
    assert r.maybe_start(background=False) and srv.sent == ["ok", "ok"]


def test_new_key_is_checked_straight_away():
    srv, now = Srv(), [0.0]
    r = KeyReporter(srv, check=lambda k: "rejected" if k.startswith("N") else "ok", interval=10**9, clock=lambda: now[0])
    r.maybe_start(background=False)
    srv.state.google_key = "N" * 30
    assert r.maybe_start(background=False) and srv.sent == ["ok", "rejected"]


def test_no_key_means_no_check_or_report():
    srv = Srv()
    srv.state.google_key = ""
    r = KeyReporter(srv, check=lambda k: 1 / 0)
    assert not r.maybe_start(background=False) and srv.sent == []


def test_server_errors_do_not_break_the_bot():
    class Down(Srv):
        def poll(self, **kw):
            raise ServerError("down")
    r = KeyReporter(Down(), check=lambda k: "ok")
    assert r.run() == "ok"
