import threading
import unittest

from autonomy.object_finder import ObjectFinder, find_object


class TestObjectFinder(unittest.TestCase):
    def test_found_after_rotating(self):
        turns, seen = [], []

        def detect(name):
            seen.append(name)
            return {"found": len(seen) == 3, "cx": 0.5, "area": 0.3, "label": name}

        result = find_object("red ball", detect, turns.append, lambda *_: None, sleep_fn=lambda _: None)
        self.assertTrue(result["found"])
        self.assertEqual(result["scans"], 3)
        self.assertEqual(turns, [45, 45])

    def test_full_360_not_found(self):
        turns = []
        result = find_object("teddy", lambda _: {"found": False}, turns.append, lambda *_: None, sleep_fn=lambda _: None)
        self.assertFalse(result["found"])
        self.assertFalse(result["aborted"])
        self.assertEqual(result["scans"], 8)
        self.assertEqual(turns, [45] * 7)

    def test_safety_abort(self):
        actions = []
        safe = [True]

        def detect(_):
            safe[0] = False
            return {"found": False}

        result = find_object("toy", detect, lambda degrees: actions.append(degrees), lambda *args: actions.append(args), is_safe_fn=lambda: safe[0], sleep_fn=lambda _: None)
        self.assertTrue(result["aborted"])
        self.assertEqual(actions, [])

    def test_centering_and_approach_stop(self):
        moves, detections = [], [
            {"found": True, "cx": 0.85, "area": 0.04, "label": "ball"},
            {"found": True, "cx": 0.50, "area": 0.10, "label": "ball"},
            {"found": True, "cx": 0.50, "area": 0.25, "label": "ball"},
        ]
        result = ObjectFinder(lambda _: detections.pop(0), lambda _: None, lambda *args: moves.append(args), sleep_fn=lambda _: None).find("ball")
        self.assertTrue(result["found"])
        self.assertEqual(result["approach_steps"], 2)
        self.assertEqual([move[0] for move in moves], ["turn_right", "forward"])

    def test_custom_celebration_and_speech(self):
        celebrated, spoken = [], []
        result = find_object(
            "duck", lambda _: {"found": True, "cx": 0.5, "area": 0.5, "label": "duck"},
            lambda _: None, lambda *_: None, celebrate_action=lambda: celebrated.append(True),
            speak_fn=spoken.append, sleep_fn=lambda _: None,
        )
        self.assertTrue(result["found"])
        self.assertEqual(celebrated, [True])
        self.assertEqual(spoken, ["I found the duck!"])


if __name__ == "__main__":
    unittest.main()
