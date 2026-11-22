from thecoderbot.app import pairing_loop
from thecoderbot.server import ServerError


class FakeServer:
    def __init__(self, polls):
        self.polls, self.state = list(polls), type("S", (), {"clear": lambda s: None})()

    def ensure_registered(self):
        pass

    def poll(self):
        p = self.polls.pop(0)
        if isinstance(p, Exception):
            raise p
        return p


class Disp:
    def __init__(self):
        self.qr, self.msgs = [], []

    def show(self, t, s=""):
        self.msgs.append(t)

    def show_qr(self, url, caption=""):
        self.qr.append((url, caption))


def test_shows_qr_until_paired():
    d = Disp()
    srv = FakeServer([
        ServerError("down"),
        {"status": "unpaired", "pair_code": "ABCD2345", "pair_url": "https://x/setup.php?pair=ABCD2345"},
        {"status": "paired", "location": "palo"},
    ])
    r = pairing_loop(srv, d, "the Coder Bot", sleep=lambda s: None)
    assert r["location"] == "palo"
    assert d.qr == [("https://x/setup.php?pair=ABCD2345", "Manager: scan to set up  ABCD-2345")]
    assert "No connection" in d.msgs


class State:
    def __init__(self, device_id="d1", secret="s"):
        self.device_id, self.secret = device_id, secret


def _srv(polls, state=None):
    srv = FakeServer(polls)
    srv.state = state or State()
    return srv


def test_paired_bot_shows_setup_qr_at_boot():
    from thecoderbot.app import manage_screen
    d, slept = Disp(), []
    shown = manage_screen(_srv([{"status": "paired"}]), d, "https://x/setup.php", 8, sleep=slept.append)
    assert shown and slept == [8]
    assert d.qr[0][0] == "https://x/setup.php" and "Already set up" in d.qr[0][1]


def test_unpaired_or_new_bot_skips_setup_qr():
    from thecoderbot.app import manage_screen
    d = Disp()
    assert not manage_screen(_srv([], State("", "")), d, "u", 8, sleep=lambda s: None)  # never registered
    assert not manage_screen(_srv([{"status": "unpaired"}]), d, "u", 8, sleep=lambda s: None)
    assert not manage_screen(_srv([{"status": "revoked"}]), d, "u", 8, sleep=lambda s: None)
    assert d.qr == []


def test_offline_or_disabled_skips_setup_qr():
    from thecoderbot.app import manage_screen
    d = Disp()
    assert not manage_screen(_srv([ServerError("down")]), d, "u", 8, sleep=lambda s: None)
    assert not manage_screen(_srv([{"status": "paired"}]), d, "u", 0, sleep=lambda s: None)
    assert d.qr == []


def test_setup_qr_names_the_location():
    from thecoderbot.app import manage_screen
    st = State()
    st.location, st.location_name = "paloalto", "Palo Alto, CA"
    d = Disp()
    manage_screen(_srv([{"status": "paired"}], st), d, "u", 1, sleep=lambda s: None)
    assert "Set up for Palo Alto, CA" in d.qr[0][1]
    assert d.qr[0][0] == "u?loc=paloalto"
