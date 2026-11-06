"""Pike13 Desk API client + QR payload parsing.

ASSUMPTION: the QR code encodes the Pike13 person id, either as a bare number,
"pike13:<id>", or a URL containing /people/<id>. Verify against a real member
QR and adjust `parse_person_id` if your franchise's codes differ.
Endpoint paths follow Pike13 Desk API v2; confirm against your account.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import requests

_ID_PATTERNS = [
    re.compile(r"^\s*(\d+)\s*$"),
    re.compile(r"^\s*pike13:(\d+)\s*$", re.I),
    re.compile(r"/people/(\d+)"),
]


def parse_person_id(payload: str) -> Optional[int]:
    for pat in _ID_PATTERNS:
        m = pat.search(payload or "")
        if m:
            return int(m.group(1))
    return None


@dataclass
class Student:
    person_id: int
    first_name: str
    next_session: Optional[str] = None  # human-readable, e.g. "Python Level 2 on Sat 10:00 AM"


class Pike13Error(Exception):
    pass


class Pike13Client:
    def __init__(self, subdomain: str, token: str, session=None, timeout: float = 8.0):
        self.base = f"https://{subdomain}.pike13.com/api/v2/desk"
        self.token = token
        self.http = session or requests
        self.timeout = timeout

    def _get(self, path: str, params=None) -> dict:
        r = self.http.get(
            f"{self.base}/{path}",
            headers={"Authorization": f"Bearer {self.token}"},
            params=params,
            timeout=self.timeout,
        )
        if r.status_code != 200:
            raise Pike13Error(f"{path}: HTTP {r.status_code}")
        return r.json()

    def get_student(self, person_id: int) -> Student:
        data = self._get(f"people/{person_id}")
        people = data.get("people") or []
        if not people:
            raise Pike13Error(f"person {person_id} not found")
        first = people[0].get("first_name") or "friend"
        return Student(person_id, first, self._next_session(person_id))

    def _next_session(self, person_id: int) -> Optional[str]:
        now = datetime.now(timezone.utc).isoformat()
        data = self._get("visits", {"person_ids": person_id, "from": now, "sort": "start_at"})
        for v in data.get("visits", []):
            start = v.get("start_at") or v.get("event_occurrence", {}).get("start_at")
            name = v.get("service_name") or v.get("event_occurrence", {}).get("name")
            if start and name:
                return f"{name} on {format_when(start)}"
        return None


def format_when(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
    return dt.strftime("%a %b %-d at %-I:%M %p")
