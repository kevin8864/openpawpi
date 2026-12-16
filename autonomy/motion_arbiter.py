"""Priority and lease arbitration for all companion-mode motion."""
from __future__ import annotations

import threading
import time
from enum import Enum, IntEnum
from typing import Callable, Optional


class MotionPriority(IntEnum):
    P0_SAFETY = 0
    P1_USER = 1
    P2_LIFE = 2


class Posture(str, Enum):
    STANDING = "STANDING"
    SITTING = "SITTING"
    LYING = "LYING"
    TILTED = "TILTED"


class MotionArbiter:
    """Single-owner motion gate with generation-based cancellation."""

    ACTION_DURATIONS_S = {
        "shake_hands": 2.6,
        "bow": 4.5,
        "stretch": 5.5,
        "moonwalk": 5.0,
        "wave": 3.5,
        "sit": 1.5,
        "lie_down": 1.5,
        "stand": 1.0,
    }

    def __init__(self, pose_fn: Callable[..., object], action_fn: Callable[..., object], stop_fn: Callable[[], object], settle_s: float = 0.5, sleep_fn: Callable[[float], object] = time.sleep):
        self.pose_fn = pose_fn
        self.action_fn = action_fn
        self.stop_fn = stop_fn
        self.settle_s = settle_s
        self.sleep_fn = sleep_fn
        self.lease_epoch = 0
        self.posture = Posture.STANDING
        self.paused = False
        self.safety_latched = False
        self._lock = threading.RLock()
        self._exec_lock = threading.Lock()

    @property
    def current_epoch(self) -> int:
        with self._lock:
            return self.lease_epoch

    def emergency_stop(self) -> None:
        with self._lock:
            self.lease_epoch += 1
            self.safety_latched = True
        # Explicit hardware stop runs outside _exec_lock so it NEVER blocks behind a sleeping action!
        try:
            self.stop_fn()
        except Exception:
            pass

    def clear_safety(self) -> None:
        with self._lock:
            self.safety_latched = False

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = bool(paused)
            self.lease_epoch += 1

    def _can_user(self) -> bool:
        return not self.paused and not self.safety_latched

    def _stand_if_needed(self, expected_epoch: int) -> bool:
        with self._lock:
            if expected_epoch != self.lease_epoch or not self._can_user():
                return False
            if self.posture not in (Posture.LYING, Posture.TILTED):
                return True
        self.pose_fn(roll=0.0, pitch=0.0, yaw=0.0, height=-10.0, x_shift=0.0, run_time=500)
        with self._lock:
            self.posture = Posture.STANDING
        self.sleep_fn(0.3)
        with self._lock:
            return expected_epoch == self.lease_epoch and self._can_user()

    def run_user_action(self, action_name: str, *args, **kwargs) -> bool:
        with self._exec_lock:
            with self._lock:
                if not self._can_user():
                    return False
                self.lease_epoch += 1
                my_epoch = self.lease_epoch
            if not self._stand_if_needed(my_epoch):
                return False
            self.action_fn(action_name, *args, **kwargs)
            self.sleep_fn(self.ACTION_DURATIONS_S.get(action_name, 2.0) + self.settle_s)
            with self._lock:
                if my_epoch != self.lease_epoch or self.safety_latched:
                    return False
                if action_name == "sit":
                    self.posture = Posture.SITTING
                elif action_name == "lie_down":
                    self.posture = Posture.LYING
                elif action_name == "stand":
                    self.posture = Posture.STANDING
            return True

    def run_user_pose(self, **pose_kw) -> bool:
        with self._exec_lock:
            with self._lock:
                if not self._can_user():
                    return False
                self.lease_epoch += 1
                my_epoch = self.lease_epoch
            if not self._stand_if_needed(my_epoch):
                return False
            requested_posture = pose_kw.get("posture")
            pose_args = dict(pose_kw)
            pose_args.pop("posture", None)
            self.pose_fn(**pose_args)
            run_time_ms = pose_args.get("run_time", 0)
            try:
                clip_s = max(0.0, float(run_time_ms) / 1000.0)
            except (TypeError, ValueError):
                clip_s = 0.0
            self.sleep_fn(clip_s + self.settle_s)
            with self._lock:
                if my_epoch != self.lease_epoch or self.safety_latched:
                    return False
                if requested_posture is not None:
                    try:
                        self.posture = requested_posture if isinstance(requested_posture, Posture) else Posture[str(requested_posture).upper()]
                    except (KeyError, TypeError):
                        pass
            return True

    def run_life_pose(self, expected_epoch: int, **pose_kw) -> bool:
        with self._lock:
            if self.paused or self.safety_latched or expected_epoch != self.lease_epoch:
                return False
            self.pose_fn(**pose_kw)
            return True


# Short name retained for callers that model the tiers as a generic priority enum.
Priority = MotionPriority
