"""Main loop: IDLE (scan QR) -> ACTIVE (track face, converse) -> IDLE."""
import threading
import time

import cv2

from .config import Config
from .llm import Chat
from .pike13 import Pike13Client, Pike13Error, parse_person_id
from .qr import QRScanner
from .tracker import FaceFinder, PanController


class Camera:
    def __init__(self, dev_mode: bool, index: int):
        self.pc2 = None
        if not dev_mode:
            try:
                from picamera2 import Picamera2
                self.pc2 = Picamera2()
                self.pc2.configure(self.pc2.create_preview_configuration(
                    main={"size": (640, 480), "format": "BGR888"}))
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


def build_io(cfg: Config):
    if cfg.dev_mode:
        from .display import NullDisplay
        from .servo import NullServo
        from .speech import ConsoleListener, ConsoleSpeaker
        return NullDisplay(), NullServo(), ConsoleSpeaker(), ConsoleListener()
    from .display import LcdDisplay
    from .servo import Servo
    from .speech import Listener, Speaker
    return LcdDisplay(), Servo(cfg.servo_gpio), Speaker(), Listener()


def main():
    cfg = Config.from_env()
    display, servo, speaker, listener = build_io(cfg)
    cam, qr, faces, pan = Camera(cfg.dev_mode, cfg.camera_index), QRScanner(), FaceFinder(), PanController()
    pike = Pike13Client(cfg.pike13_subdomain, cfg.pike13_token)

    chat, last_face = None, 0.0
    stop_talk = threading.Event()

    def conversation(c: Chat):
        while not stop_talk.is_set():
            q = listener.listen()
            if not q or stop_talk.is_set():
                continue
            display.show("Thinking...")
            try:
                speaker.say(c.ask(q))
            except Exception as e:  # network/API hiccup must not kill the demo
                print("LLM error:", e)
                speaker.say("Hmm, my brain is having trouble. Ask me again!")
            display.show("Ask me anything!")

    display.show(f"Hi, I'm {cfg.bot_name}!", "Show your QR code")
    while True:
        frame = cam.read()
        if frame is None:
            time.sleep(0.05)
            continue
        if chat is None:
            payload = qr.scan(frame)
            pid = parse_person_id(payload) if payload else None
            if pid:
                try:
                    student = pike.get_student(pid)
                except Pike13Error as e:
                    print("Pike13 error:", e)
                    display.show("Oops", "Ask a teacher for help")
                    time.sleep(3)
                    display.show(f"Hi, I'm {cfg.bot_name}!", "Show your QR code")
                    continue
                chat, last_face = Chat(cfg.anthropic_key, cfg.llm_model, cfg.bot_name, student), time.time()
                stop_talk.clear()
                greet = f"Hi {student.first_name}!" + (
                    f" Your next class is {student.next_session}." if student.next_session else "")
                display.show(f"Hi {student.first_name}!", student.next_session or "")
                speaker.say(greet + " Ask me anything!")
                threading.Thread(target=conversation, args=(chat,), daemon=True).start()
        else:
            face = faces.largest_face(frame)
            if face:
                last_face = time.time()
            servo.set(pan.update(face, frame.shape[1]))
            if time.time() - last_face > cfg.lost_face_seconds:
                stop_talk.set()
                chat = None
                servo.set(90); pan.angle = 90
                display.show(f"Hi, I'm {cfg.bot_name}!", "Show your QR code")


if __name__ == "__main__":
    main()
