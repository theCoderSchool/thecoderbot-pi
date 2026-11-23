"""Main loop: IDLE (scan QR) -> ACTIVE (track face, converse) -> IDLE."""
import threading
import time
from typing import Optional

import cv2

from .config import Config
from .llm import Chat, LLMKeyError, check_key
from .pike13 import parse_guid
from .qr import QRScanner
from .server import NeedsPairing, ServerClient, ServerError
from .state import DeviceState
from .tracker import FaceFinder, FaceFollower, PanController, PredictivePanController


class Camera:
    def __init__(self, dev_mode: bool, index: int):
        self.pc2 = None
        if not dev_mode:
            try:
                from picamera2 import Picamera2
                self.pc2 = Picamera2()
                self.pc2.configure(self.pc2.create_preview_configuration(
                    main={"size": (640, 480), "format": "BGR888"}, queue=False))  # latest frame, not an old queued one
                self.pc2.start()
                return
            except ImportError:
                pass
        self.cap = cv2.VideoCapture(index)

    def read(self):
        if self.pc2:
            return self.pc2.capture_array()
        ok, f = self.cap.read()
        return f if ok else None


KEY_MSG = ("I can't answer questions right now. "
           "Please ask a Code Coach to check my Google key in the setup page.")


def place_from_code(code: str) -> str:
    """Pike13 location code (e.g. 'paloalto') -> a hint for the model. BOT_PLACE overrides this."""
    return f"the area with location code '{code}'" if code else ""


def build_io(cfg: Config):
    if cfg.dev_mode:
        from .display import NullDisplay
        from .servo import NullServo
        from .speech import ConsoleListener, ConsoleSpeaker
        return NullDisplay(cfg.preview_path), NullServo(), ConsoleSpeaker(), ConsoleListener()
    from .display import LcdDisplay
    from .servo import Servo
    from .speech import Listener, Speaker
    return LcdDisplay(), Servo(cfg.servo_gpio, speed=cfg.servo_speed), Speaker(cfg.piper_voice, cfg.audio_output), Listener(gain=cfg.mic_gain, device=cfg.audio_input)


def pairing_loop(server: ServerClient, display, bot_name: str, sleep=time.sleep) -> dict:
    """Show a QR until a manager pairs this bot on their phone. Returns the 'paired' poll result."""
    while True:
        try:
            server.ensure_registered()
            r = server.poll()
        except NeedsPairing:
            continue  # state was cleared; re-register on the next loop
        except ServerError as e:
            print("server:", e)
            display.show("No connection", "Check Wi-Fi / internet")
            sleep(5)
            continue
        status = r["status"]
        if status == "paired":
            return r
        if status == "revoked":
            display.show("Disconnected", "Ask your manager")
            sleep(10)
            server.state.clear()  # fall back to a fresh registration
            continue
        code = r["pair_code"]
        display.show_qr(r["pair_url"], f"Manager: scan to set up  {code[:4]}-{code[4:]}")
        sleep(3)


class KeyReporter:
    """Checks the Google key with Google and tells the server only the result, never the key: at startup,
    whenever the key changes, then about once a day. Runs in a background thread so the camera never waits."""

    def __init__(self, server: ServerClient, check=check_key, interval: float = 86400.0, clock=time.time):
        self.server, self.check, self.interval, self.clock = server, check, interval, clock
        self.checked_key, self.last = None, 0.0
        self._busy = threading.Lock()

    def due(self) -> bool:
        key = self.server.state.google_key
        return bool(key) and (key != self.checked_key or self.clock() - self.last >= self.interval)

    def report(self, status: str) -> None:
        self.last = self.clock()
        try:
            self.server.poll(key_status=status)
        except (NeedsPairing, ServerError) as e:
            print("key report:", e)

    def run(self) -> Optional[str]:
        key = self.server.state.google_key
        if not key:
            return None
        status = self.check(key)
        self.checked_key = key
        self.report(status)
        return status

    def maybe_start(self, background: bool = True) -> bool:
        if not self.due() or not self._busy.acquire(blocking=False):
            return False

        def go():
            try:
                self.run()
            finally:
                self._busy.release()
        if background:
            threading.Thread(target=go, daemon=True).start()
        else:
            go()
        return True


def manage_screen(server: ServerClient, display, setup_url: str, seconds: float = 8.0,
                  sleep=time.sleep) -> bool:
    """Boot hint for a bot that is already paired: show a QR to the setup page for a few seconds so a
    manager can change the Google key or location without typing the URL. A bot that is not paired
    skips this; its pairing QR (pairing_loop) stays up until someone scans it. Returns True if shown."""
    if seconds <= 0 or not (server.state.device_id and server.state.secret):
        return False
    try:
        if server.poll().get("status") != "paired":
            return False
    except (NeedsPairing, ServerError):
        return False  # offline or forgotten: nothing to manage yet
    loc = getattr(server.state, "location", "")
    name = getattr(server.state, "location_name", "") or loc
    if loc:  # the page then says so if the manager is signed in to a different location
        from urllib.parse import quote
        setup_url += "?loc=" + quote(loc)
    display.show_qr(setup_url, (f"Set up for {name}. Manager?" if loc else "Already set up. Manager?")
                    + "\nScan to change the key or location")
    sleep(seconds)
    return True


def main():
    cfg = Config.from_env()
    display, servo, speaker, listener = build_io(cfg)
    cam, qr, faces = Camera(cfg.dev_mode, cfg.camera_index), QRScanner(), FaceFinder()
    predictive = cfg.track_mode == "predictive"
    if predictive and cfg.servo_speed < 150:
        print(f"[track] TRACK_MODE=predictive works best with SERVO_SPEED=200 or more (it is {cfg.servo_speed:.0f})")
    pan = (PredictivePanController(lag=cfg.track_lag, follow=cfg.track_gain, invert=cfg.track_invert,
                                   camera_on_head=cfg.camera_on_head, fov=cfg.track_fov,
                                   min_angle=cfg.track_min_angle, max_angle=cfg.track_max_angle) if predictive else
           PanController(invert=cfg.track_invert, camera_on_head=cfg.camera_on_head, fov=cfg.track_fov,
                         click=cfg.track_step, max_click=cfg.track_max_step, latency=cfg.track_wait,
                         min_angle=cfg.track_min_angle, max_angle=cfg.track_max_angle))
    follower = FaceFollower(faces, pan, servo, debug=cfg.debug)
    if cfg.track_threaded:
        follower.start()
    state = DeviceState.load(cfg.state_path)
    server = ServerClient(cfg.server_url, state, tz=cfg.timezone)

    def place() -> str:
        return state.location_name or state.location

    def where() -> str:
        return f"Location: {place()}" if place() else ""

    def idle_screen():
        display.show(f"Hi, I'm {cfg.bot_name}!", "Show your QR code", footer=where())

    def ready():
        pairing_loop(server, display, cfg.bot_name)
        idle_screen()

    reporter = KeyReporter(server)
    manage_screen(server, display, cfg.server_url + "/setup.php", cfg.setup_qr_seconds)
    ready()
    reporter.maybe_start()
    chat, last_face, last_payload = None, 0.0, None
    last_poll, last_preview, frame_n, face_box = time.time(), 0.0, 0, None
    stop_talk = threading.Event()
    banner, greeting = [], []  # text over the camera picture while talking to a student
    # CHAT_FACE: while talking to a student the screen shows cartoon eyes and the head holds still
    mood, notice, who = ["listening"], [""], [""]  # what the eyes are doing / a message to show instead of the greeting
    activity = [time.time()]                        # last question or answer: a quiet chat times out

    def limit_msg() -> str:
        return "I can't turn any further!" if pan.limit_hit else ""

    def set_banner(*lines):
        banner[:] = [l for l in lines if l]
        if not cfg.preview and banner and not cfg.chat_face:  # no camera picture: use the plain screen
            display.show(banner[0], " ".join(banner[1:]))

    def status(text):
        set_banner(*greeting, text)

    def say(text: str):
        # stay on "Thinking..." until the voice has been synthesized and sound is about to start
        def start():
            mood[0] = "speaking"
        speaker.say(text, on_start=start)
        activity[0] = time.time()

    def conversation(c: Chat, intro: str, can_answer: bool):
        say(intro)
        while can_answer and not stop_talk.is_set():
            status("Ask me anything!")
            mood[0] = "listening"
            q = listener.listen()
            if not q or stop_talk.is_set():
                continue
            activity[0] = time.time()
            status("Thinking...")
            mood[0] = "thinking"
            try:
                answer = c.ask(q)
                say(answer)
            except LLMKeyError as e:
                print("LLM key problem:", e)
                reporter.report("rejected")  # so the setup page can tell the manager
                status("Brain not working. Ask your manager")
                notice[0] = "My brain isn't working. Ask your manager!"
                say(KEY_MSG)
                stop_talk.set()  # no point listening again until the next student
                mood[0] = "idle"
                return
            except Exception as e:  # network/API hiccup must not kill the demo
                print("LLM error:", e)
                say("Hmm, my brain is having trouble. Ask me again!")
        mood[0] = "idle"

    def chat_over() -> bool:
        if time.time() - activity[0] > cfg.chat_idle_seconds:
            return True  # nobody has asked or answered for a while
        # the eyes screen doesn't look at the camera at all (a kid's face isn't always in view while talking)
        return not cfg.chat_face and time.time() - last_face > cfg.lost_face_seconds

    def end_chat():
        nonlocal chat, face_box
        stop_talk.set()
        chat = None
        face_box = None
        follower.unfreeze()
        follower.recenter(force=True)
        if not cfg.preview:
            idle_screen()

    while True:
        if chat is not None and cfg.chat_face:
            # eyes mode: no camera, no face checks, the head stays put; the chat ends when it goes quiet
            now = time.time()
            if chat_over():
                end_chat()
                continue
            if now - last_preview >= 1 / 12:
                last_preview = now
                display.show_eyes(notice[0] or f"Hi {who[0]}, ask me anything!", mood[0], now)
            time.sleep(0.03)
            continue
        frame = cam.read()
        if frame is None:
            time.sleep(0.05)
            continue
        if chat is None and time.time() - last_poll > cfg.poll_seconds:
            # idle: check in with the server so a new Google key, a revoke or an expired login is noticed
            last_poll = time.time()
            try:
                if server.poll().get("status") != "paired":
                    ready()
                    continue
            except NeedsPairing:
                ready()
                continue
            except ServerError as e:
                print("poll:", e)
            reporter.maybe_start()
        frame_n += 1
        if cfg.track_threaded or chat is not None or frame_n % 2 == 0:  # old single loop, idle: every other frame
            follower.submit(frame)
        face_box = follower.face_box
        last_face = max(last_face, follower.last_face)
        if time.time() - last_face > cfg.recenter_seconds:
            # lost them (maybe out past the end of the turn): look straight ahead again
            if follower.recenter() and cfg.debug:
                print("[track] no face -> head back to centre")
        if chat is None and time.time() - last_face > cfg.lost_face_seconds:
            follower.recenter(force=True)  # nobody there: look straight ahead
            face_box = None
        if chat is None:
            payload = qr.scan(frame)
            barcode = parse_guid(payload) if payload else None
            if cfg.preview and time.time() - last_preview >= 1.0 / cfg.preview_fps:
                last_preview = time.time()
                display.show_frame(frame, (f"{place()}\n" if place() else "") + "Scan the student QR code",
                                   qr.last_points, bool(barcode), face_box, alert=limit_msg())
            if cfg.debug and payload != last_payload:  # print each new scan once, not every frame
                last_payload = payload
                if payload:
                    print(f"[debug] QR decoded: {payload!r}")
                    print(f"[debug] UUID found: {barcode}" if barcode
                          else "[debug] no Pike13-style UUID in that QR -> ignoring")
            if barcode:
                try:
                    student = server.lookup(barcode)
                except NeedsPairing:
                    ready()
                    continue
                except ServerError as e:
                    print("server:", e)
                    display.show("Oops", "Try again in a moment")
                    time.sleep(3)
                    idle_screen()
                    continue
                if cfg.debug:
                    print(f"[debug] server answer: {server.last_lookup}")
                if student is None:
                    if cfg.debug and "debug" not in server.last_lookup:
                        print("[debug] for Pike13 details add 'debug' => true to the server's thecoderbot_config.php")
                    # the card may simply belong to a different location than the one this bot is logged in to
                    display.show("Hmm", "I don't know that code", f"Is this card from {place()}?" if place() else "")
                    time.sleep(3)
                    idle_screen()
                    continue
                key = state.google_key or cfg.google_key
                who[0], notice[0], mood[0] = student.first_name, "", "speaking"
                chat, last_face = Chat(key, cfg.llm_model, cfg.bot_name, student,
                            place=cfg.place or place_from_code(state.location), tz=cfg.timezone, search=cfg.llm_search), time.time()
                stop_talk.clear()
                activity[0] = time.time()
                if cfg.chat_face:
                    follower.freeze()  # hold the head; the kid and the bot now focus on each other
                greet = f"Hi {student.first_name}!" + (
                    f" Your next class is {student.next_session}." if student.next_session
                    else " You don't have any classes coming up." if student.no_upcoming else "")
                greeting[:] = [f"Hi {student.first_name}!",
                               student.next_session or ("No upcoming classes" if student.no_upcoming else "")]
                if key:
                    status("Ask me anything!")
                    intro = greet + " Ask me anything!"
                else:  # optional key: still greet, but say plainly that questions are off
                    print("No Google API key set; questions disabled")
                    status("Questions need a key")
                    notice[0] = f"Hi {student.first_name}! I can't answer questions yet."
                    intro = (greet + " I can't answer questions yet. "
                             "Please ask a Code Coach to add my Google key in the setup page.")
                    stop_talk.set()
                threading.Thread(target=conversation, args=(chat, intro, bool(key)), daemon=True).start()
        else:
            if cfg.preview and time.time() - last_preview >= 1.0 / cfg.preview_fps:
                last_preview = time.time()
                display.show_frame(frame, "\n".join(banner), None, False, face_box, alert=limit_msg())
            if chat_over():
                end_chat()


if __name__ == "__main__":
    main()
