import tempfile
import unittest
from pathlib import Path

from autonomy import EventType, ProactiveEventLoop, SafetyGuard
from brain.nanobot_config import load_persona


class TestAutonomy(unittest.TestCase):
    def test_safety(self):
        stops = []
        guard = SafetyGuard(lambda: stops.append(1), 0.3)
        self.assertTrue(guard.check_obstacle(0.1)["triggered"])
        self.assertTrue(guard.check_cliff(True)["triggered"])
        self.assertFalse(guard.check_obstacle(0.4)["triggered"])
        self.assertFalse(guard.check_obstacle(float("nan"))["triggered"])
        self.assertFalse(guard.check_obstacle(-1)["triggered"])
        self.assertFalse(guard.check_obstacle(float("inf"))["triggered"])
        self.assertEqual(len(stops), 2)

    def test_priority_and_cooldown(self):
        now = [0.0]; calls = []
        guard = SafetyGuard(lambda: calls.append("stop"))
        loop = ProactiveEventLoop(lambda n, r: calls.append(("known", n)), lambda: calls.append("unknown"), lambda t: calls.append(("voice", t)), guard, 10, lambda: now[0])
        loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": "A"})
        loop.submit_event(EventType.VOICE_COMMAND, {"text": "hi"})
        loop.submit_event(EventType.SAFETY_STOP, {"reason": "x"})
        loop.step_once(); self.assertEqual(calls[-1], "stop")
        loop.step_once(); self.assertEqual(calls[-1], ("voice", "hi"))
        loop.step_once(); loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": "A"}); self.assertTrue(loop.step_once()["skipped"])
        now[0] = 11; loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": "A"}); loop.step_once(); self.assertEqual(calls.count(("known", "A")), 2)

    def test_unknown_and_utf8(self):
        now = [0.0]; seen = []
        loop = ProactiveEventLoop(lambda *a: None, lambda: seen.append(1), lambda t: None, SafetyGuard(lambda: None), 5, lambda: now[0])
        loop.submit_event(EventType.PERSON_SEEN, {}); loop.step_once(); loop.submit_event(EventType.PERSON_SEEN, {}); self.assertTrue(loop.step_once()["skipped"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); (p / "IDENTITY.md").write_text("你好", encoding="utf-8")
            self.assertIn("你好", load_persona(p))

    def test_fifo_and_independent_cooldowns(self):
        calls, now = [], [0.0]
        loop = ProactiveEventLoop(lambda n, r: calls.append(n), lambda: None, lambda t: None, SafetyGuard(lambda: None), 10, lambda: now[0])
        for name in ("A", "B", "C"):
            loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": name})
        for _ in range(3): loop.step_once()
        self.assertEqual(calls, ["A", "B", "C"])
        loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": "A"})
        self.assertTrue(loop.step_once()["skipped"])
        loop.submit_event(EventType.PERSON_SEEN, {"matched": True, "name": "B"})
        self.assertTrue(loop.step_once()["skipped"])

    def test_unknown_cooldown_expiry(self):
        now, seen = [0.0], []
        loop = ProactiveEventLoop(lambda *a: None, lambda: seen.append(1), lambda t: None, SafetyGuard(lambda: None), 5, lambda: now[0])
        loop.submit_event(EventType.PERSON_SEEN, {}); loop.step_once()
        now[0] = 6
        loop.submit_event(EventType.PERSON_SEEN, {}); loop.step_once()
        self.assertEqual(len(seen), 2)

    def test_reentrant_callback_can_submit(self):
        calls = []
        loop = None
        def voice(text):
            calls.append(text)
            loop.submit_event(EventType.VOICE_COMMAND, {"text": "nested"})
        loop = ProactiveEventLoop(lambda *a: None, lambda: None, voice, SafetyGuard(lambda: None))
        loop.submit_event(EventType.VOICE_COMMAND, {"text": "first"})
        loop.step_once(); loop.step_once()
        self.assertEqual(calls, ["first", "nested"])


if __name__ == "__main__":
    unittest.main()
