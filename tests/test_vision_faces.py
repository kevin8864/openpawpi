import tempfile
import unittest
import json
import math
from pathlib import Path

from vision import CameraCapture, FaceRegistry


class VisionFacesTest(unittest.TestCase):
    def test_enroll_recognize_persist_remove(self):
        with tempfile.TemporaryDirectory() as d:
            r = FaceRegistry(Path(d), threshold=.9)
            r.enroll("James", [1, 0], "Dad")
            r.enroll("Nina", [0, 1], "Mom")
            r.enroll("Andy", [1, 1], "Kid")
            self.assertEqual(r.recognize([0.99, .01])["name"], "James")
            self.assertFalse(r.recognize([-1, 0])["matched"])
            self.assertEqual(FaceRegistry(Path(d), threshold=.9).recognize([0, 1])["name"], "Nina")
            with self.assertRaises(ValueError): r.enroll("../bad", [1, 0])
            self.assertTrue(r.remove_person("Andy")); self.assertFalse(r.remove_person("Andy"))

    def test_mock_camera(self):
        c = CameraCapture(mode="mock")
        self.assertEqual(c.capture_frame(), c.capture_frame()); self.assertTrue(c.capture_frame())
        c.close()

    def test_unicode_reserved_and_invalid_embeddings(self):
        with tempfile.TemporaryDirectory() as d:
            r = FaceRegistry(d)
            for name in ("王爷爷", "朱奶奶", "牛爷爷", "陈奶奶"):
                r.enroll(name, [1, 0])
            for name in ("CON", "prn", "AUX", "NUL", "COM1", "LPT9"):
                with self.assertRaises(ValueError): r.enroll(name, [1, 0])
            for value in (math.nan, math.inf, -math.inf):
                with self.assertRaises(ValueError): r.enroll("bad" + str(value), [value])
            with self.assertRaises(ValueError): r.enroll("empty", [])
            self.assertFalse(r.recognize([1, 0, 0])["matched"])

    def test_malformed_registry_is_backed_up(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            path.write_text("{not json", encoding="utf-8")
            r = FaceRegistry(d)
            self.assertTrue((Path(d) / "registry.json.corrupt").exists())
            r.enroll("Recover", [1, 0])
            self.assertEqual(r.list_people()[0]["name"], "Recover")


if __name__ == "__main__": unittest.main()
