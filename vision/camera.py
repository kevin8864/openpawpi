from __future__ import annotations

import hashlib
import os
import urllib.request


DEFAULT_ROS_SNAPSHOT_URL = "http://127.0.0.1:8080/snapshot?topic=/usb_cam/image_raw"


class CameraCapture:
    def __init__(self, mode: str = "auto", device_index: int = 0, snapshot_url: str | None = None):
        if mode not in {"auto", "mock", "opencv", "http"}:
            raise ValueError("mode must be auto, mock, opencv, or http")
        self.device_index = device_index
        self.snapshot_url = snapshot_url or os.getenv("OPENPAWPI_CAM_SNAPSHOT_URL", DEFAULT_ROS_SNAPSHOT_URL)
        self._cap = None
        self.mode = mode
        if mode in {"auto", "http"}:
            try:
                with urllib.request.urlopen(self.snapshot_url, timeout=0.6) as resp:
                    probe = resp.read()
                if len(probe) > 2000 and probe[:2] == b"\xff\xd8":
                    self.mode = "http"
                    return
            except Exception:
                if mode == "http":
                    raise
        if mode in {"auto", "opencv"}:
            try:
                import cv2
                cap = cv2.VideoCapture(device_index)
                if cap.isOpened(): self._cap = cap; self._cv2 = cv2; self.mode = "opencv"
                elif mode == "opencv": raise RuntimeError("camera unavailable")
                else:
                    cap.release()
                    self.mode = "mock"
            except Exception:
                if mode == "opencv": raise
                self.mode = "mock"

    def capture_frame(self) -> bytes:
        if self.mode == "http":
            with urllib.request.urlopen(self.snapshot_url, timeout=2.0) as resp:
                return resp.read()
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
