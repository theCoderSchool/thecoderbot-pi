import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # dotenv optional
    pass


@dataclass
class Config:
    pike13_subdomain: str = ""
    pike13_token: str = ""
    anthropic_key: str = ""
    llm_model: str = "claude-haiku-5-5"
    bot_name: str = "Robo"
    servo_gpio: int = 17
    camera_index: int = 0
    dev_mode: bool = False
    lost_face_seconds: float = 8.0

    @classmethod
    def from_env(cls) -> "Config":
        e = os.environ.get
        return cls(
            pike13_subdomain=e("PIKE13_SUBDOMAIN", ""),
            pike13_token=e("PIKE13_ACCESS_TOKEN", ""),
            anthropic_key=e("ANTHROPIC_API_KEY", ""),
            llm_model=e("LLM_MODEL", "claude-haiku-5-5"),
            bot_name=e("BOT_NAME", "Robo"),
            servo_gpio=int(e("SERVO_GPIO", "17")),
            camera_index=int(e("CAMERA_INDEX", "0")),
            dev_mode=e("DEV_MODE", "0") == "1",
            lost_face_seconds=float(e("LOST_FACE_SECONDS", "8")),
        )
