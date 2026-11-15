"""Persistent device identity + the Google key, in a 0600 JSON file. Never committed (see .gitignore)."""
import json
import os
from dataclasses import asdict, dataclass


@dataclass
class DeviceState:
    path: str
    device_id: str = ""
    secret: str = ""
    google_key: str = ""
    location: str = ""  # Pike13 location code from the server, e.g. "paloalto"
    location_name: str = ""  # friendly name for the screen, e.g. "Palo Alto, CA"

    @classmethod
    def load(cls, path: str) -> "DeviceState":
        st = cls(path=path)
        try:
            with open(path) as f:
                d = json.load(f)
            st.device_id = d.get("device_id", "")
            st.secret = d.get("secret", "")
            st.google_key = d.get("google_key", "")
            st.location = d.get("location", "")
            st.location_name = d.get("location_name", "")
        except (OSError, ValueError):
            pass
        return st

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        data = asdict(self)
        data.pop("path")
        tmp = self.path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def clear(self) -> None:
        self.device_id = self.secret = self.google_key = self.location = self.location_name = ""
        try:
            os.remove(self.path)
        except OSError:
            pass
