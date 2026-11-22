"""Client for the AppServer /thecoderbot API (the server holds the Pike13 token; the Pi never sees it)."""
import hashlib
import secrets
from typing import Optional

import requests

from .pike13 import Student, format_class
from .state import DeviceState


class ServerError(Exception):
    pass


class NeedsPairing(Exception):
    """Bot must be (re)paired: status is unpaired, needs_reauth or revoked."""
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ServerClient:
    def __init__(self, base_url: str, state: DeviceState, session=None, timeout: float = 10.0, tz: str = ""):
        self.base = base_url.rstrip("/")
        self.state = state
        self.http = session or requests
        self.timeout = timeout
        self.tz = tz  # school's timezone (IANA name) for saying class times; blank = the Pi's own

    def _post(self, script: str, data: dict):
        try:
            r = self.http.post(f"{self.base}/{script}", json=data, timeout=self.timeout)
        except requests.RequestException as e:
            raise ServerError(f"network: {e}")
        try:
            body = r.json()
        except ValueError:
            raise ServerError(f"{script}: HTTP {r.status_code}, not JSON")
        return r.status_code, body

    last_lookup: dict = {}

    def _auth(self, **extra) -> dict:
        return {"device_id": self.state.device_id, "secret": self.state.secret, **extra}

    def ensure_registered(self) -> None:
        if self.state.device_id and self.state.secret:
            return
        secret = secrets.token_hex(32)
        code, body = self._post("register.php",
                                {"secret_hash": hashlib.sha256(secret.encode()).hexdigest()})
        if code != 200 or not body.get("ok"):
            raise ServerError(f"register failed: {code} {body.get('error')}")
        self.state.device_id, self.state.secret = body["device_id"], secret
        self.state.save()

    def poll(self, ack_key: bool = False, key_status: Optional[str] = None) -> dict:
        """Returns the poll JSON. Saves a delivered Google key and acks it. `key_status` ('ok', 'rejected'
        or 'unreachable') reports the result of checking that key with Google; never the key itself."""
        extra = {"ack_key": 1} if ack_key else {}
        if key_status:
            extra["key_status"] = key_status
        code, body = self._post("poll.php", self._auth(**extra))
        if code == 401:  # server forgot us (e.g. purged): start over
            self.state.clear()
            raise NeedsPairing("unknown_device")
        if code != 200 or not body.get("ok"):
            raise ServerError(f"poll failed: {code} {body.get('error')}")
        loc, name = body.get("location") or "", body.get("location_name") or ""
        if loc and (loc != self.state.location or name != self.state.location_name):
            self.state.location, self.state.location_name = loc, name
            self.state.save()
        key = body.get("google_key")
        if key:
            self.state.google_key = key
            self.state.save()
            return self.poll(ack_key=True)
        return body

    def lookup(self, barcode: str) -> Optional[Student]:
        """Student for a scanned barcode, or None if Pike13 doesn't know it."""
        code, body = self._post("student.php", self._auth(barcode=barcode))
        self.last_lookup = {"http": code, **{k: v for k, v in body.items() if k != "first_name"}}
        if code == 403 and body.get("error") in ("needs_pairing", "needs_reauth", "revoked"):
            raise NeedsPairing(body["error"])
        if code == 429:
            raise ServerError("rate_limited")
        if code != 200 or not body.get("ok"):
            raise ServerError(f"lookup failed: {code} {body.get('error')}")
        if not body.get("found"):
            return None
        nxt = body.get("next_class")
        when = format_class(nxt["name"], nxt["start_at"], tz=self.tz) if nxt else None
        return Student(body["first_name"], when, no_upcoming=bool(body.get("classes_checked")) and not nxt)
