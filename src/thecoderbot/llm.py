from datetime import datetime
from pathlib import Path
from typing import List

from .pike13 import Student, get_tz

PROMPT_FILE = Path(__file__).resolve().parents[2] / "bot_prompt.txt"  # the franchisee-editable prompt (see that file)
FALLBACK_PROMPT = ("You are {bot}, a friendly robot greeter at a kids' coding school front desk. "
                   "You are talking out loud with a child named {name}. {next_class} "
                   "Reply in 1-3 short sentences, simple words, no emoji or markdown. "
                   "Never ask for personal info. For anything you don't know, say a Code Coach can help. {now} {place}")
_warned = set()


def load_prompt(path=None) -> str:
    """The prompt text from bot_prompt.txt (read fresh each time, so edits apply to the next question).
    Lines starting with # are notes and are dropped. A missing or empty file falls back to a short prompt."""
    path = Path(path) if path else PROMPT_FILE
    try:
        text = "\n".join(l for l in path.read_text(encoding="utf-8").splitlines()
                         if not l.lstrip().startswith("#")).strip()
    except OSError:
        text = ""
    if not text:
        if str(path) not in _warned:
            _warned.add(str(path))
            print(f"[prompt] {path} is missing or empty; using the short built-in prompt")
        return FALLBACK_PROMPT
    return text


def build_system(bot: str, student: Student, now: datetime = None, place: str = "", prompt_path=None, tz: str = "") -> str:
    now = (now or datetime.now().astimezone()).astimezone(get_tz(tz))
    values = {
        "bot": bot,
        "name": student.first_name,
        "next_class": (f"Their next class is {student.next_session}." if student.next_session
                       else "They have no upcoming classes booked." if student.no_upcoming
                       else "You don't know their next class."),
        "now": f"Right now it is {now.strftime('%A, %B %-d, %Y, %-I:%M %p')} ({now.tzname()}).",
        "place": f"This school is in {place}." if place else "",
    }
    text = load_prompt(prompt_path)
    for k, v in values.items():  # plain replace, so other { } in the file are harmless
        text = text.replace("{" + k + "}", v)
    return text


NO_LOOKUP = ("\nYou are not connected to the internet and can NOT look anything up. If a question needs "
             "current or outside information (weather, news, scores, prices, what's happening now), say plainly "
             "that you can't look things up on the internet, then offer to ask a Code Coach or answer what you "
             "already know. Never guess or make up current facts.")


SEARCH_NOTE = ("\nYou can search the internet for current or outside information (weather, news, scores, what's "
               "happening now). Use it when a question needs it, then answer in 1-3 short spoken sentences with no "
               "links, no source names and no markdown. Keep it kid-friendly; if the results aren't suitable for "
               "children or you can't find a clear answer, say a Code Coach can help.")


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

    def __init__(self, api_key: str, model: str, search: bool = True):
        from google import genai  # imported lazily so tests/laptops without it still work
        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.search = search  # Grounding with Google Search: lets the bot look things up on the internet

    def _call(self, system: str, contents, search: bool) -> str:
        from google.genai import types
        cfg = types.GenerateContentConfig(system_instruction=system + (SEARCH_NOTE if search else NO_LOOKUP),
                                          max_output_tokens=300 if search else 200,
                                          tools=[types.Tool(google_search=types.GoogleSearch())] if search else None)
        resp = self._client.models.generate_content(model=self.model, contents=contents, config=cfg)
        # join only the spoken text parts (newer models also return "thought" parts)
        parts = (resp.candidates[0].content.parts if resp.candidates and resp.candidates[0].content else None) or []
        text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))
        return (text or resp.text or "").strip()

    def generate(self, system: str, history: List[dict]) -> str:
        from google.genai import types
        contents = [types.Content(role="user" if m["role"] == "user" else "model",
                                  parts=[types.Part(text=m["content"])]) for m in history]
        try:
            return self._call(system, contents, self.search)
        except Exception as e:
            if self.search:  # search unavailable (quota, not allowed on this key...): answer without it rather than fail
                print(f"[llm] search failed ({e}); answering without it")
                try:
                    return self._call(system, contents, False)
                except Exception as e2:
                    e = e2
            if is_key_problem(e):
                raise LLMKeyError(str(e)) from e
            raise


class Chat:
    def __init__(self, api_key: str, model: str, bot: str, student: Student, client=None, place: str = "", tz: str = "",
                 search: bool = True):
        self.client = client or (GeminiClient(api_key, model, search) if api_key else DisabledClient())
        self.bot, self.student, self.place, self.tz = bot, student, place, tz
        self.history: List[dict] = []

    def ask(self, text: str) -> str:
        self.history.append({"role": "user", "content": text})
        system = build_system(self.bot, self.student, place=self.place, tz=self.tz)  # fresh date/time every turn
        out = self.client.generate(system, self.history[-12:])
        self.history.append({"role": "assistant", "content": out})
        return out
