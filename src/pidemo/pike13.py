"""Pike13 bits the Pi needs. The Pi never talks to Pike13: the server does (see server.py)."""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def parse_guid(payload: str) -> Optional[str]:
    """Pike13 member QR codes decode to a UUID, which is the person's barcode."""
    m = _UUID.search(payload or "")
    return m.group(0).lower() if m else None


@dataclass
class Student:
    first_name: str
    next_session: Optional[str] = None  # e.g. "Python 2 on Sat Nov 8 at 10:00 AM"
    no_upcoming: bool = False  # classes were checked and none are booked (vs. lookup failed)


def format_when(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
    return dt.strftime("%a %b %-d at %-I:%M %p")
