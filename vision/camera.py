from __future__ import annotations

import hashlib


class CameraCapture:
    def __init__(self, mode: str = "auto", device_index: int = 0):
        if mode not in {"auto", "mock", "opencv"}:
            raise ValueError("mode must be auto, mock, or opencv")
        self.device_index = device_index
        self._cap = None
        self.mode = mode
        if mode in {"auto", "opencv"}:
            try:
                import cv2
                cap = cv2.VideoCapture(device_index)
                if cap.isOpened(): self._cap = cap; self._cv2 = cv2; self.mode = "opencv"
                elif mode == "opencv": raise RuntimeError("camera unavailable")
                else: cap.release()
            except Exception:
                if mode == "opencv": raise
                self.mode = "mock"

    def capture_frame(self) -> bytes:
        if self.mode == "opencv":
            ok, frame = self._cap.read()
            if not ok: raise RuntimeError("unable to capture frame")
            ok, encoded = self._cv2.imencode(".jpg", frame)
            if not ok: raise RuntimeError("unable to encode frame")
            return encoded.tobytes()
        return b"OPENPAWPI_MOCK_FRAME_" + hashlib.sha256(b"openpawpi-camera-mock").digest()

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
