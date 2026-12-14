"""IMU-based Fall Detection & Servo Protection Guard for PuppyPi (zero external deps)."""
from __future__ import annotations

import base64
import json
import math
import os
import re
import socket
import struct
import threading
import time
from typing import Callable, Optional


def compute_tilt_deg(ax: float, ay: float, az: float) -> float:
    """Return body tilt angle in degrees relative to upright +Z gravity (0=upright, 90=side, 180=upside-down)."""
    norm = math.sqrt(ax * ax + ay * ay + az * az)
    if norm < 1e-3:
        return 0.0
    cos_theta = max(-1.0, min(1.0, az / norm))
    return math.degrees(math.acos(cos_theta))


class FallDetectorState:
    """Debounced fall state machine: triggers only after sustained tilt > threshold."""

    def __init__(self, tilt_threshold_deg: float = 50.0, sustain_s: float = 0.8, recover_deg: float = 25.0, cooldown_s: float = 25.0):
        self.tilt_threshold_deg = tilt_threshold_deg
        self.sustain_s = sustain_s
        self.recover_deg = recover_deg
        self.cooldown_s = cooldown_s
        self._tilted_since: Optional[float] = None
        self._fallen = False
        self._last_alert_at = -1e9

    def update(self, tilt_deg: float, now: Optional[float] = None) -> Optional[str]:
        """Feed latest tilt angle. Returns 'fallen', 'recovered', or None."""
        t = time.monotonic() if now is None else now
        if tilt_deg >= self.tilt_threshold_deg:
            if self._tilted_since is None:
                self._tilted_since = t
            elif (t - self._tilted_since) >= self.sustain_s and not self._fallen:
                self._fallen = True
                if (t - self._last_alert_at) >= self.cooldown_s:
                    self._last_alert_at = t
                    return "fallen"
        elif tilt_deg <= self.recover_deg:
            self._tilted_since = None
            if self._fallen:
                self._fallen = False
                return "recovered"
        else:
            self._tilted_since = None
        return None


class IMUFallGuard:
    """Background rosbridge IMU subscriber that stops servos & calls for help when PuppyPi tips over."""

    def __init__(
        self,
        on_fall: Callable[[float], None],
        on_recover: Optional[Callable[[], None]] = None,
        host: str = "127.0.0.1",
        port: int = 9090,
        tilt_threshold_deg: float = 50.0,
    ):
        self.on_fall = on_fall
        self.on_recover = on_recover
        self.host = host
        self.port = port
        self.state = FallDetectorState(tilt_threshold_deg=tilt_threshold_deg)
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        threading.Thread(target=self._loop, daemon=True, name="imu-fall-guard").start()

    def stop(self) -> None:
        self._running = False

    @staticmethod
    def _send_ws(sock: socket.socket, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        mask = os.urandom(4)
        hdr = bytearray([0x81])
        n = len(data)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr.extend(struct.pack("!H", n))
        else:
            hdr.append(0x80 | 127)
            hdr.extend(struct.pack("!Q", n))
        hdr.extend(mask)
        sock.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _emergency_stop_servos(self, sock: socket.socket) -> None:
        try:
            self._send_ws(sock, {"op": "advertise", "topic": "/puppy_control/velocity", "type": "puppy_control/Velocity"})
            self._send_ws(sock, {"op": "publish", "topic": "/puppy_control/velocity", "msg": {"x": 0.0, "y": 0.0, "yaw_rate": 0.0}})
        except Exception:
            pass

    def _loop(self) -> None:
        pat = re.compile(r'"linear_acceleration":\{"x":([-\d.eE+]+),"y":([-\d.eE+]+),"z":([-\d.eE+]+)\}')
        while self._running:
            sock: Optional[socket.socket] = None
            try:
                sock = socket.create_connection((self.host, self.port), timeout=2.0)
                key = base64.b64encode(os.urandom(16)).decode("ascii")
                req = (
                    f"GET / HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n"
                    f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
                )
                sock.sendall(req.encode("ascii"))
                if b"101" not in sock.recv(1024):
                    sock.close()
                    time.sleep(5.0)
                    continue
                self._send_ws(sock, {"op": "subscribe", "topic": "/ros_robot_controller/imu_raw", "throttle_rate": 200})
                sock.settimeout(2.5)
                buf = ""
                while self._running:
                    try:
                        chunk = sock.recv(4096)
                        if not chunk:
                            break
                        buf += chunk.decode("utf-8", errors="ignore")
                        if len(buf) > 16384:
                            buf = buf[-8192:]
                        matches = list(pat.finditer(buf))
                        if matches:
                            m = matches[-1]
                            buf = buf[m.end():]
                            ax, ay, az = float(m.group(1)), float(m.group(2)), float(m.group(3))
                            tilt = compute_tilt_deg(ax, ay, az)
                            ev = self.state.update(tilt)
                            if ev == "fallen":
                                self._emergency_stop_servos(sock)
                                try:
                                    self.on_fall(tilt)
                                except Exception:
                                    pass
                            elif ev == "recovered" and self.on_recover:
                                try:
                                    self.on_recover()
                                except Exception:
                                    pass
                    except socket.timeout:
                        continue
            except Exception:
                time.sleep(5.0)
            finally:
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
