"""End-to-end: real ServerClient against the PHP server + fakes.
Run via:  RUN_CMD='cd <thecoderbot-pi> && .venv/bin/pytest tests/test_e2e_server.py' <AppServer>/thecoderbot/tests/run.sh
Skipped unless T_BASE is set."""
import os
import re

import pytest
import requests

from thecoderbot.server import NeedsPairing, ServerClient
from thecoderbot.state import DeviceState

BASE = os.environ.get("T_BASE")
pytestmark = pytest.mark.skipif(not BASE, reason="needs the local PHP test stack (T_BASE)")
MGR = {"testlogin": "testloc|7|manager|goodtoken|Jane"}
BC = "e0a0ad6e-f95a-4d57-8f21-83d24795c600"


def manager_pairs(pair_url, key):
    page = requests.get(pair_url, cookies=MGR).text
    csrf = re.search(r'name="csrf" value="([0-9a-f]+)"', page).group(1)
    code = re.search(r"pair=([A-Z0-9]{8})", pair_url).group(1)
    return requests.post(BASE + "/setup.php", cookies=MGR,
                         data={"csrf": csrf, "action": "pair", "pair": code, "google_key": key}).text


def test_full_pairing_and_lookup(tmp_path):
    state = DeviceState(path=str(tmp_path / "state.json"))
    c = ServerClient(BASE, state)
    c.ensure_registered()
    r = c.poll()
    assert r["status"] == "unpaired" and len(r["pair_code"]) == 8

    with pytest.raises(NeedsPairing):
        c.lookup(BC)

    assert "Done!" in manager_pairs(r["pair_url"], "GOODKEYGOODKEYGOODKEY12345")
    r = c.poll()
    assert r["status"] == "paired" and r["location"] == "testloc"
    assert state.google_key == "GOODKEYGOODKEYGOODKEY12345"
    assert DeviceState.load(state.path).google_key == state.google_key

    s = c.lookup(BC)
    assert s.first_name == "Ada" and "Python 2" in s.next_session
    assert c.lookup("11111111-1111-1111-1111-111111111111") is None

    # manager disconnects the bot from the setup page
    page = requests.get(BASE + "/setup.php", cookies=MGR).text
    csrf = re.search(r'name="csrf" value="([0-9a-f]+)"', page).group(1)
    requests.post(BASE + "/setup.php", cookies=MGR,
                  data={"csrf": csrf, "action": "revoke", "device_id": state.device_id})
    with pytest.raises(NeedsPairing) as e:
        c.lookup(BC)
    assert e.value.reason == "revoked"
