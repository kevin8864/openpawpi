"""Thread-safe hardware lease and application mode manager."""
from __future__ import annotations

import subprocess
import threading
import time
from enum import Enum
from typing import Any, Callable, Optional


class RobotMode(str, Enum):
    COMPANION = "companion"
    AR_ARENA = "ar_arena"
    STOCK_REMOTE = "stock_remote"
    TRANSITIONING = "transitioning"


class ModeManager:
    """Own the exclusive hardware leases shared by companion, AR, and remote modes."""

    def __init__(
        self,
        ar_cmd: Any = None,
        on_enter_companion: Optional[Callable[[], Any]] = None,
        on_enter_ar: Optional[Callable[[], Any]] = None,
        on_enter_remote: Optional[Callable[[], Any]] = None,
        on_fall_in_ar: Optional[Callable[[], Any]] = None,
        spawn_fn: Callable[..., Any] = subprocess.Popen,
        kill_timeout_s: float = 3.0,
    ):
        self.ar_cmd = ar_cmd
        self.on_enter_companion = on_enter_companion
        self.on_enter_ar = on_enter_ar
        self.on_enter_remote = on_enter_remote
        self.on_fall_in_ar = on_fall_in_ar
        self.spawn_fn = spawn_fn
        self.kill_timeout_s = float(kill_timeout_s)
        self._lock = threading.RLock()
        self._mode = RobotMode.COMPANION
        self._ar_process: Any = None
        self._transitioning = False
        self._watchdog: Optional[threading.Thread] = None
        self._watchdog_stop = threading.Event()
        self._ar_retries = 0

    @property
    def mode(self) -> str:
        with self._lock:
            return self._mode.value

    def _call(self, callback: Optional[Callable[[], Any]]) -> None:
        if callback is not None:
            callback()

    def _stop_ar_locked(self) -> None:
        proc = self._ar_process
        self._watchdog_stop.set()
        self._ar_process = None
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                deadline = time.monotonic() + self.kill_timeout_s
                while proc.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                if proc.poll() is None:
                    proc.kill()
                    try:
                        proc.wait(timeout=max(0.1, self.kill_timeout_s))
                    except Exception:
                        pass
        except Exception:
            # A process that disappeared between poll and signal is already stopped.
            pass

    def _spawn_ar_locked(self) -> None:
        if self.ar_cmd is None:
            self._ar_process = None
            return
        command = self.ar_cmd
        if isinstance(command, str):
            command = [command]
        self._watchdog_stop = threading.Event()
        try:
            self._ar_process = self.spawn_fn(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except TypeError:
            # Small test/dry-run spawners commonly accept only the command.
            self._ar_process = self.spawn_fn(command)
        self._watchdog = threading.Thread(target=self._watch_ar, daemon=True, name="openpawpi-ar-watchdog")
        self._watchdog.start()

    def _watch_ar(self) -> None:
        while not self._watchdog_stop.wait(0.2):
            with self._lock:
                proc = self._ar_process
                if self._mode != RobotMode.AR_ARENA or proc is None:
                    return
                crashed = proc.poll() is not None
                if not crashed:
                    continue
                self._ar_process = None
                self._ar_retries += 1
                # Always recover to the safe companion lease; never respawn in a loop.
                self._transitioning = True
                try:
                    self._call(self.on_enter_companion)
                except Exception:
                    pass
                self._mode = RobotMode.COMPANION
                self._transitioning = False
                return

    def handle_fall_in_ar(self) -> dict:
        """Release AR leases after a fall and return to the safe companion mode."""
        with self._lock:
            if self._mode != RobotMode.AR_ARENA:
                return self.get_status()
            if self.on_fall_in_ar is not None:
                try:
                    self.on_fall_in_ar()
                except Exception:
                    pass
        return self.switch_mode(RobotMode.COMPANION.value)

    def switch_mode(self, target: str) -> dict:
        """Atomically switch modes, returning the resulting status."""
        try:
            requested = RobotMode(str(target).strip().lower())
        except ValueError:
            raise ValueError(f"invalid mode: {target}")
        if requested == RobotMode.TRANSITIONING:
            raise ValueError("transitioning is an internal mode")
        with self._lock:
            if requested == self._mode and not self._transitioning:
                return self.get_status()
            self._transitioning = True
            self._mode = RobotMode.TRANSITIONING
            try:
                self._stop_ar_locked()
                if requested == RobotMode.COMPANION:
                    self._call(self.on_enter_companion)
                elif requested == RobotMode.AR_ARENA:
                    self._call(self.on_enter_ar)
                    self._spawn_ar_locked()
                else:
                    self._call(self.on_enter_remote)
                self._mode = requested
                if requested != RobotMode.AR_ARENA:
                    self._ar_retries = 0
            except Exception:
                self._stop_ar_locked()
                try:
                    self._call(self.on_enter_companion)
                finally:
                    self._mode = RobotMode.COMPANION
                return self.get_status()
            finally:
                self._transitioning = False
            return self.get_status()

    def is_voice_motion_allowed(self) -> bool:
        with self._lock:
            return self._mode == RobotMode.COMPANION and not self._transitioning

    def is_camera_allowed(self) -> bool:
        with self._lock:
            return self._mode == RobotMode.COMPANION and not self._transitioning

    def get_status(self) -> dict:
        with self._lock:
            mode = self._mode.value
            if mode == RobotMode.COMPANION.value:
                leases = {k: True for k in ("servos", "camera", "eyes", "speaker", "fall_guard")}
            elif mode == RobotMode.AR_ARENA.value:
                leases = {"servos": True, "camera": True, "eyes": True, "speaker": True, "fall_guard": True}
            else:
                leases = {k: False for k in ("servos", "camera", "eyes", "speaker", "fall_guard")}
            return {
                "mode": mode,
                "transitioning": self._transitioning,
                "ar_running": bool(self._ar_process is not None and self._ar_process.poll() is None),
                "leases": leases,
            }

