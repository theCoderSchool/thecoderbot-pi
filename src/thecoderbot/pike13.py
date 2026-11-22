"""Pike13 bits the Pi needs. The Pi never talks to Pike13: the server does (see server.py)."""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def parse_guid(payload: str) -> Optional[str]:
    """Pike13 member QR codes decode to a UUID, which is the person's barcode."""
    m = _UUID.search(payload or "")
    return m.group(0).lower() if m else None


@dataclass
class Student:
    first_name: str
    next_session: Optional[str] = None  # e.g. "Python 2 tomorrow at 5pm"
    no_upcoming: bool = False  # classes were checked and none are booked (vs. lookup failed)


def get_tz(name: str = ""):
    """A tzinfo for an IANA name like 'America/Los_Angeles', or None (= the Pi's own timezone).
    A bad name is reported once and ignored."""
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        if name not in _bad_tz:
            _bad_tz.add(name)
            print(f"[time] unknown TIMEZONE {name!r}; using the Pi's own timezone")
        return None


_bad_tz = set()


def say_time(dt: datetime) -> str:
    """5:00 PM -> '5pm', 5:30 PM -> '5:30pm', 12:00 -> 'noon', 0:00 -> 'midnight'."""
    if (dt.hour, dt.minute) == (12, 0):
        return "noon"
    if (dt.hour, dt.minute) == (0, 0):
        return "midnight"
    h = dt.hour % 12 or 12
    return f"{h}{'' if dt.minute == 0 else ':%02d' % dt.minute}{'am' if dt.hour < 12 else 'pm'}"


def format_when(iso: str, now: Optional[datetime] = None, tz: str = "") -> str:
    """A start time the way a person says it, in the school's local time:
    'today at 5pm', 'tomorrow at 5:30pm', 'on Wednesday at 4pm', 'on Wednesday, November 20 at 4pm'."""
    zone = get_tz(tz)
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:  # no offset given: assume UTC, as Pike13 does
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(zone)
    now = (now or datetime.now(timezone.utc)).astimezone(zone)
    days = (dt.date() - now.date()).days
    at = f"at {say_time(dt)}"
    if days <= 0:
        return f"today {at}"
    if days == 1:
        return f"tomorrow {at}"
    if days < 7:
        return f"on {dt.strftime('%A')} {at}"
    return f"on {dt.strftime('%A, %B')} {dt.day} {at}"


def spoken_name(name: str) -> str:
    """Class names are spoken aloud: '1:1' means 'one on one', not 'one colon one'."""
    return re.sub(r"\b1\s*:\s*1\b", "one on one", name)


def format_class(name: str, iso: str, now: Optional[datetime] = None, tz: str = "") -> str:
    """'Python 2 today at 5pm'."""
    return f"{spoken_name(name)} {format_when(iso, now, tz)}"
