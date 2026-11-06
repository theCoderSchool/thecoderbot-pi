import cv2


class QRScanner:
    def __init__(self):
        self._det = cv2.QRCodeDetector()

    def scan(self, frame_bgr):
        """Return decoded string or None."""
        text, _, _ = self._det.detectAndDecode(frame_bgr)
        return text or None
