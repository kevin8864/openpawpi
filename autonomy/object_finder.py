"""A cautious, kid-friendly routine for finding and approaching an object."""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Mapping, Optional


class ObjectFinder:
    """Scan, center on, and approach a named object using small safe motions.

    ``detect_fn`` is called with the target name and returns a mapping containing
    ``found``, ``cx`` (normalized horizontal center), ``area`` and ``label``.
    ``rotate_fn`` receives degrees and ``move_fn`` receives a direction and a
    short duration.  Hardware adapters can keep these callbacks tiny and easy
    to test without making this routine know about a particular robot SDK.
    """

    def __init__(
        self,
        detect_fn: Callable[[str], Mapping[str, Any]],
        rotate_fn: Callable[[float], object],
        move_fn: Callable[[str, float], object],
        *,
        is_safe_fn: Callable[[], bool] = lambda: True,
        stop_event: Optional[object] = None,
        sleep_fn: Callable[[float], object] = time.sleep,
        celebrate_action: Optional[Callable[[], object]] = None,
        speak_fn: Optional[Callable[[str], object]] = None,
        stop_area: float = 0.20,
        max_scans: int = 8,
        max_approach_steps: int = 4,
        settle_seconds: float = 0.15,
        turn_pulse_seconds: float = 0.20,
        forward_pulse_seconds: float = 0.25,
        center_tolerance: float = 0.12,
    ) -> None:
        if max_scans < 1 or max_approach_steps < 0:
            raise ValueError("max_scans must be positive and max_approach_steps non-negative")
        if not 0 <= stop_area <= 1:
            raise ValueError("stop_area must be between 0 and 1")
        self.detect_fn = detect_fn
        self.rotate_fn = rotate_fn
        self.move_fn = move_fn
        self.is_safe_fn = is_safe_fn
        self.stop_event = stop_event
        self.sleep_fn = sleep_fn
        self.celebrate_action = celebrate_action
        self.speak_fn = speak_fn
        self.stop_area = stop_area
        self.max_scans = max_scans
        self.max_approach_steps = max_approach_steps
        self.settle_seconds = settle_seconds
        self.turn_pulse_seconds = turn_pulse_seconds
        self.forward_pulse_seconds = forward_pulse_seconds
        self.center_tolerance = center_tolerance

    def _stopped(self) -> bool:
        event = self.stop_event
        event_set = event.is_set() if hasattr(event, "is_set") else bool(event)
        return event_set or not bool(self.is_safe_fn())

    def _aborted(self, scans: int, steps: int, detection: Optional[Mapping[str, Any]]) -> dict:
        return {
            "found": False,
            "aborted": True,
            "scans": scans,
            "approach_steps": steps,
            "detection": dict(detection or {}),
        }

    def _success(self, scans: int, steps: int, detection: Mapping[str, Any]) -> dict:
        if self.celebrate_action is not None:
            self.celebrate_action()
        if self.speak_fn is not None:
            self.speak_fn(f"I found the {detection.get('label') or 'object'}!")
        return {
            "found": True,
            "aborted": False,
            "scans": scans,
            "approach_steps": steps,
            "label": detection.get("label"),
            "detection": dict(detection),
        }

    def find(self, target_name: str) -> dict:
        scans = 0
        steps = 0
        detection: Optional[Mapping[str, Any]] = None

        for scan in range(self.max_scans):
            if self._stopped():
                return self._aborted(scans, steps, detection)
            detection = self.detect_fn(target_name) or {}
            scans += 1
            if detection.get("found"):
                break
            if scan + 1 < self.max_scans:
                if self._stopped():
                    return self._aborted(scans, steps, detection)
                self.rotate_fn(45)
                self.sleep_fn(self.settle_seconds)
        else:
            return {"found": False, "aborted": False, "scans": scans, "approach_steps": steps, "detection": dict(detection or {})}

        while detection and float(detection.get("area", 0.0) or 0.0) < self.stop_area:
            if steps >= self.max_approach_steps or self._stopped():
                return self._aborted(scans, steps, detection) if self._stopped() else {
                    "found": False, "aborted": False, "scans": scans,
                    "approach_steps": steps, "detection": dict(detection),
                }
            cx = float(detection.get("cx", 0.5) or 0.5)
            if cx < 0.5 - self.center_tolerance:
                direction = "turn_left"
                duration = self.turn_pulse_seconds
            elif cx > 0.5 + self.center_tolerance:
                direction = "turn_right"
                duration = self.turn_pulse_seconds
            else:
                direction = "forward"
                duration = self.forward_pulse_seconds
            self.move_fn(direction, duration)
            steps += 1
            self.sleep_fn(self.settle_seconds)
            if self._stopped():
                return self._aborted(scans, steps, detection)
            detection = self.detect_fn(target_name) or {}
            scans += 1

        if self._stopped():
            return self._aborted(scans, steps, detection)
        return self._success(scans, steps, detection or {})


def find_object(target_name: str, detect_fn: Callable[[str], Mapping[str, Any]], rotate_fn: Callable[[float], object], move_fn: Callable[[str, float], object], **kwargs: Any) -> dict:
    """Convenience wrapper around :class:`ObjectFinder`."""
    return ObjectFinder(detect_fn, rotate_fn, move_fn, **kwargs).find(target_name)
