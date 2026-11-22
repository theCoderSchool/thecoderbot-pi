import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # dotenv optional
    pass


@dataclass
class Config:
    server_url: str = "https://server.thecoderschool.com/thecoderbot"
    state_path: str = ""
    google_key: str = ""          # optional override (dev); normally delivered at pairing
    llm_model: str = "gemini-3.5-flash-lite"
    llm_search: bool = True       # let the bot search the internet (Grounding with Google Search) for current facts
    bot_name: str = "the Coder Bot"
    servo_gpio: int = 12
    servo_speed: float = 90.0     # degrees/second the head glides at (higher = snappier, less smooth)
    camera_index: int = 0
    dev_mode: bool = False
    debug: bool = False
    lost_face_seconds: float = 8.0
    chat_face: bool = True        # while talking to a student: cartoon eyes, head held still (False = camera view, head follows)
    chat_idle_seconds: float = 60.0  # end a chat after this long with no question or answer
    recenter_seconds: float = 3.0  # no face for this long: head returns to centre (the chat itself ends after lost_face_seconds)
    poll_seconds: float = 20.0
    timezone: str = ""            # school's timezone for class times, e.g. America/Los_Angeles (blank = the Pi's own)
    place: str = ""  # optional override of where the school is, e.g. "Palo Alto, California"
    preview: bool = True          # show the camera on the LCD while waiting for a QR code
    preview_fps: float = 8.0
    preview_path: str = ""        # dev: also/instead write the view to this PNG
    mic_gain: float = 1.0         # software boost for a quiet microphone (1 = off)
    setup_qr_seconds: float = 8.0  # how long an already-paired bot shows the setup QR at boot (0 = never)
    audio_input: str = ""         # part of the microphone's name; blank = first USB audio device
    camera_on_head: bool = True  # True if the camera turns with the head
    track_invert: bool = False    # flip if the head turns away from you instead of toward you
    track_step: float = 2.0       # degrees the head turns per step while following (smaller = slower, smoother)
    track_max_step: float = 10.0  # biggest step when the face is far off centre
    track_wait: float = 0.3       # seconds to wait after each step for the camera picture to catch up
    track_mode: str = "step"      # "step" = click, wait, look again (default); "predictive" = smooth, acts on every frame
    track_lag: float = 0.15       # predictive: seconds from commanding the head to seeing it in the picture
    track_gain: float = 0.5       # predictive: fraction of the remaining turn made per frame (higher = snappier, may buzz)
    track_threaded: bool = True   # face detection on its own thread: ~5x more face checks per second (0 = old single loop)
    track_min_angle: float = 20.0  # head limits in degrees (90 = straight ahead); an SG90 can't go past ~0..180
    track_max_angle: float = 160.0
    track_fov: float = 62.0       # camera's horizontal field of view in degrees
    piper_voice: str = "models/piper/en_US-lessac-medium.onnx"  # blank or missing file = espeak-ng
    audio_output: str = ""        # part of the speaker's name (see `aplay -l`) or an ALSA device like plughw:3,0; blank = system default
    lcd_rotate: int = 2           # 0 = as the panel boots, 2 = turned 180 degrees (as the kit is mounted)

    @classmethod
    def from_env(cls) -> "Config":
        e = os.environ.get
        return cls(
            server_url=e("SERVER_URL", cls.server_url).rstrip("/"),
            state_path=e("THECODERBOT_STATE", os.path.expanduser("~/.thecoderbot/state.json")),
            google_key=e("GOOGLE_API_KEY", ""),
            llm_model=e("LLM_MODEL", cls.llm_model),
            llm_search=e("LLM_SEARCH", "1") == "1",
            bot_name=e("BOT_NAME", "the Coder Bot"),
            servo_gpio=int(e("SERVO_GPIO", "12")),
            servo_speed=float(e("SERVO_SPEED", "90")),
            camera_index=int(e("CAMERA_INDEX", "0")),
            dev_mode=e("DEV_MODE", "0") == "1",
            debug=e("DEBUG", e("DEV_MODE", "0")) == "1",
            lost_face_seconds=float(e("LOST_FACE_SECONDS", "8")),
            chat_face=e("CHAT_FACE", "1") == "1",
            chat_idle_seconds=float(e("CHAT_IDLE_SECONDS", "60")),
            recenter_seconds=float(e("RECENTER_SECONDS", "3")),
            poll_seconds=float(e("POLL_SECONDS", "20")),
            place=e("BOT_PLACE", ""),
            timezone=e("TIMEZONE", "").strip(),
            mic_gain=float(e("MIC_GAIN", "1")),
            setup_qr_seconds=float(e("SETUP_QR_SECONDS", "8")),
            audio_input=e("AUDIO_INPUT", ""),
            audio_output=e("AUDIO_OUTPUT", ""),
            lcd_rotate=int(e("LCD_ROTATE", "2")),
            piper_voice=e("PIPER_VOICE", cls.piper_voice),
            camera_on_head=e("CAMERA_ON_HEAD", "1") == "1",
            track_invert=e("TRACK_INVERT", "0") == "1",
            track_fov=float(e("TRACK_FOV", "62")),
            track_mode=e("TRACK_MODE", "step").strip().lower(),
            track_lag=float(e("TRACK_LAG", "0.15")),
            track_gain=float(e("TRACK_GAIN", "0.5")),
            track_threaded=e("TRACK_THREADED", "1") == "1",
            track_min_angle=float(e("TRACK_MIN_ANGLE", "20")),
            track_max_angle=float(e("TRACK_MAX_ANGLE", "160")),
            track_step=float(e("TRACK_STEP", "2")),
            track_max_step=float(e("TRACK_MAX_STEP", "10")),
            track_wait=float(e("TRACK_WAIT", "0.3")),
            preview=e("PREVIEW", "1") == "1",
            preview_fps=float(e("PREVIEW_FPS", "8")),
            preview_path=e("PREVIEW_PATH", os.path.expanduser("~/.thecoderbot/preview.png")
                           if e("DEV_MODE", "0") == "1" else ""),
        )
