from typing import List, Optional

from .pike13 import Student

SYSTEM = """You are {bot}, a friendly robot greeter at a kids' coding school front desk.
You are talking out loud with a child named {name}. {session_line}
Rules: reply in 1-3 short sentences, simple words, upbeat, no emoji or markdown (your reply is spoken).
Never ask for personal info. If asked something unsafe or unknown, say you'll ask a teacher."""


def build_system(bot: str, student: Student) -> str:
    sl = (f"Their next class is {student.next_session}." if student.next_session
          else "You don't know their next class.")
    return SYSTEM.format(bot=bot, name=student.first_name, session_line=sl)


class Chat:
    def __init__(self, api_key: str, model: str, bot: str, student: Student, client=None):
        if client is None:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
        self.client, self.model = client, model
        self.system = build_system(bot, student)
        self.history: List[dict] = []

    def ask(self, text: str) -> str:
        self.history.append({"role": "user", "content": text})
        resp = self.client.messages.create(
            model=self.model, max_tokens=200, system=self.system,
            messages=self.history[-12:],
        )
        out = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
        self.history.append({"role": "assistant", "content": out})
        return out
