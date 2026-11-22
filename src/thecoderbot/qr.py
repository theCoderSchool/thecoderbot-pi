import cv2


class QRScanner:
    def __init__(self):
        self._det = cv2.QRCodeDetector()
        self.last_points = None  # 4 corners (x, y) of the last code seen, even if it could not be read

    def scan(self, frame_bgr):
        """Return decoded string or None."""
        text, pts, _ = self._det.detectAndDecode(frame_bgr)
        self.last_points = pts.reshape(-1, 2) if pts is not None and len(pts) else None
        return text or None
