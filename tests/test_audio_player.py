import tempfile
import unittest
import json
from pathlib import Path

from audio.player import AudioPlayer


class FakeProcess:
    def __init__(self, command): self.command, self.terminated = command, False
    def poll(self): return None if not self.terminated else 0
    def terminate(self): self.terminated = True
    def wait(self, timeout=None): return 0


class AudioPlayerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ("a.wav", "b.mp3", "c.ogg", "ignore.txt"):
            (self.root / name).touch()
        (self.root / "link.wav").symlink_to(self.root / "a.wav")

    def tearDown(self): self.tmp.cleanup()

    def test_mock_lifecycle(self):
        p = AudioPlayer(self.root, mode="mock")
        self.assertEqual(p.list_songs(), ["a.wav", "b.mp3", "c.ogg"])
        self.assertTrue(p.play_song("a.wav")["playing"])
        self.assertEqual(p.get_status()["current_song"], "a.wav")
        self.assertFalse(p.stop()["playing"])

    def test_paths(self):
        p = AudioPlayer(self.root, mode="mock")
        with self.assertRaises(ValueError): p.play_song("../secret.wav")
        with self.assertRaises(FileNotFoundError): p.play_song("missing.wav")
        with self.assertRaises(ValueError): p.play_song("ignore.txt")
        with self.assertRaises(ValueError): p.play_song("link.wav")

    def test_sing_and_dance(self):
        actions = []
        p = AudioPlayer(self.root, mode="mock")
        result = p.sing_and_dance("a.wav", actions.append, "twirl")
        self.assertEqual(actions, ["twirl"])
        self.assertEqual(result["current_song"], "a.wav")

    def test_spawn_and_terminate(self):
        made = []
        def spawn(command):
            proc = FakeProcess(command); made.append(proc); return proc
        p = AudioPlayer(self.root, mode="auto", spawner=spawn)
        p._backend, p._command = "fake", ("fake", "fake")
        p.play_song("a.wav")
        self.assertEqual(made[0].command[-1], str((self.root / "a.wav").resolve()))
        p.stop()
        self.assertTrue(made[0].terminated)

    def test_action_failure_stops_and_serializes(self):
        p = AudioPlayer(self.root, mode="mock")
        result = p.sing_and_dance("a.wav", lambda _: (_ for _ in ()).throw(RuntimeError("boom")))
        self.assertFalse(result["success"])
        self.assertFalse(p.get_status()["playing"])

    def test_stale_process_status_clears(self):
        class Done:
            def poll(self): return 0
        p = AudioPlayer(self.root, mode="mock")
        p._proc, p.current_song = Done(), "a.wav"
        self.assertFalse(p.get_status()["playing"])
        self.assertIsNone(p.current_song)


if __name__ == "__main__": unittest.main()
