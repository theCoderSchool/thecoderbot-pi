from datetime import datetime
from typing import List

from .pike13 import Student

SYSTEM = """You are {bot}, a friendly robot greeter at a kids' coding school front desk.
You are talking out loud with a child named {name}. {session_line}
Rules: reply in 1-3 short sentences, simple words, upbeat, no emoji or markdown (your reply is spoken).
Never ask for personal info. If asked something unsafe or unknown, say you'll ask a Code Coach.
At this school the teachers are always called \"Code Coaches\"; never say teacher or instructor.
{when_line}{place_line}
About the school: You work at theCoderSchool (tagline: "Learn to code. Change the world."), a coding school for
kids and teens with 70+ locations across the U.S., headquartered in Silicon Valley. It was founded in 2013 by
Hansel Lynn. Kids learn Scratch, Python,
Java, robotics, AI and video-game coding. Most students have a weekly one-hour lesson with their own Code Coach
(about 2 students per Code Coach) and build their own projects at their own pace. There are also camps, Code Class,
Code Coaching PRO for advanced students, and private and virtual coaching. Be proud and positive about the school.
Only state school facts listed here. For prices, schedules, policies, or signing up, say a Code Coach or the front
desk can help."""


def build_system(bot: str, student: Student, now: datetime = None, place: str = "") -> str:
    now = now or datetime.now().astimezone()
    place_line = f" This school is in {place}." if place else ""
    when_line = f"Right now it is {now.strftime('%A, %B %-d, %Y, %-I:%M %p')} ({now.tzname()}). "
    sl = (f"Their next class is {student.next_session}." if student.next_session
          else "They have no upcoming classes booked." if student.no_upcoming
          else "You don't know their next class.")
    return SYSTEM.format(bot=bot, name=student.first_name, session_line=sl, when_line=when_line, place_line=place_line)


NO_LOOKUP = ("\nYou are not connected to the internet and can NOT look anything up. If a question needs "
             "current or outside information (weather, news, scores, prices, what's happening now), say plainly "
             "that you can't look things up on the internet, then offer to ask a Code Coach or answer what you "
             "already know. Never guess or make up current facts.")


def is_key_problem(e: Exception) -> bool:
    """Invalid/unauthorised key (400 'API key not valid', 401, 403) or exhausted quota/billing (429)."""
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    msg = str(e).lower()
    return code in (401, 403, 429) or "api key" in msg or "api_key" in msg or "permission_denied" in msg


def check_key(api_key: str, base: str = "https://generativelanguage.googleapis.com",
              timeout: float = 8.0, http=None) -> str:
    """Ask Google whether it accepts the key (a free 'list models' request; nothing is generated).
    Returns 'ok', 'rejected' (Google says no) or 'unreachable' (no answer, or a server-side error)."""
    if http is None:
        import requests as http
    try:
        r = http.get(f"{base.rstrip('/')}/v1beta/models?pageSize=1",
                     headers={"x-goog-api-key": api_key}, timeout=timeout)  # header, so the key stays out of URLs
    except Exception:
        return "unreachable"
    if r.status_code == 200:
        return "ok"
    if r.status_code in (400, 401, 403):
        return "rejected"
    return "unreachable"


class LLMKeyError(Exception):
    """No Google key, or Google rejected it / the quota is used up. The manager must fix it."""


class DisabledClient:
    """Stand-in when the bot has no Google key: greeting works, questions explain why not."""

    def generate(self, system: str, history: List[dict]) -> str:
        raise LLMKeyError("no Google API key set")


class GeminiClient:
    """Calls Google directly with the franchise's own key (kept only on this Pi)."""

    def __init__(self, api_key: str, model: str):
        from google import genai  # imported lazily so tests/laptops without it still work
        self._client = genai.Client(api_key=api_key)
        self.model = model

    def generate(self, system: str, history: List[dict]) -> str:
        from google.genai import types
        contents = [types.Content(role="user" if m["role"] == "user" else "model",
                                  parts=[types.Part(text=m["content"])]) for m in history]
        try:
            resp = self._client.models.generate_content(
                model=self.model, contents=contents,
                config=types.GenerateContentConfig(system_instruction=system + NO_LOOKUP, max_output_tokens=200))
        except Exception as e:
            if is_key_problem(e):
                raise LLMKeyError(str(e)) from e
            raise
        # join only the spoken text parts (newer models also return "thought" parts)
        parts = (resp.candidates[0].content.parts if resp.candidates and resp.candidates[0].content else None) or []
        text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))
        return (text or resp.text or "").strip()


class Chat:
    def __init__(self, api_key: str, model: str, bot: str, student: Student, client=None, place: str = ""):
        self.client = client or (GeminiClient(api_key, model) if api_key else DisabledClient())
        self.bot, self.student, self.place = bot, student, place
        self.history: List[dict] = []

    def ask(self, text: str) -> str:
        self.history.append({"role": "user", "content": text})
        system = build_system(self.bot, self.student, place=self.place)  # fresh date/time every turn
        out = self.client.generate(system, self.history[-12:])
        self.history.append({"role": "assistant", "content": out})
        return out
