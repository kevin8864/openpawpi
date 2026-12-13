"""Priority based loop for proactive robot events."""

import heapq
import itertools
import time
import threading
from enum import Enum


class EventType(Enum):
    SAFETY_STOP = "safety_stop"
    VOICE_COMMAND = "voice_command"
    PERSON_SEEN = "person_seen"
    IDLE = "idle"


class ProactiveEventLoop:
    _priorities = {EventType.SAFETY_STOP: 0, EventType.VOICE_COMMAND: 1,
                   EventType.PERSON_SEEN: 2, EventType.IDLE: 3}

    def __init__(self, on_greet_known, on_greet_unknown, on_voice_command,
                 safety_guard, greeting_cooldown_sec: float = 300.0,
                 clock=time.monotonic):
        self.on_greet_known = on_greet_known
        self.on_greet_unknown = on_greet_unknown
        self.on_voice_command = on_voice_command
        self.safety_guard = safety_guard
        self.greeting_cooldown_sec = greeting_cooldown_sec
        self.clock = clock
        self._queue = []
        self._sequence = itertools.count()
        self._greeted_at = {}
        self._lock = threading.Lock()

    def submit_event(self, event_type, payload=None):
        if not isinstance(event_type, EventType):
            event_type = EventType(event_type)
        with self._lock:
            heapq.heappush(self._queue, (self._priorities[event_type], next(self._sequence), event_type, payload or {}))

    def step_once(self):
        with self._lock:
            if not self._queue:
                return None
            _, _, event_type, payload = heapq.heappop(self._queue)
        if event_type is EventType.SAFETY_STOP:
            return self.safety_guard.emergency_stop(payload.get("reason", "manual"))
        if event_type is EventType.VOICE_COMMAND:
            result = self.on_voice_command(payload.get("text", ""))
            return result if isinstance(result, dict) else {"handled": True, "result": result}
        if event_type is EventType.PERSON_SEEN:
            matched, name = payload.get("matched"), payload.get("name")
            key = name if matched and name else "__unknown__"
            now = self.clock()
            with self._lock:
                if key in self._greeted_at and now - self._greeted_at[key] < self.greeting_cooldown_sec:
                    return {"skipped": True, "reason": "cooldown", "name": name} if matched and name else {"skipped": True, "reason": "cooldown"}
                self._greeted_at[key] = now
            if matched and name:
                result = self.on_greet_known(name, payload.get("role"))
            else:
                result = self.on_greet_unknown()
            return result if isinstance(result, dict) else {"handled": True, "result": result}
        return {"handled": False, "event": event_type.value}
