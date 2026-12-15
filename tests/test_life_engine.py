import tempfile
import unittest
from pathlib import Path

from autonomy.life_engine import LifeEngine, RGBEyesController
from brain.dog_sounds import ensure_dog_sfx


class TestLifeEngine(unittest.TestCase):
    def test_dog_sfx_generation(self):
        with tempfile.TemporaryDirectory() as td:
            paths = ensure_dog_sfx(Path(td))
            self.assertEqual(set(paths.keys()), {"bark_happy", "purr_happy", "yawn_sleepy", "startled_yip"})
            for p in paths.values():
                self.assertTrue(p.is_file() and p.stat().st_size > 1000)

    def test_three_state_biological_rhythm_and_auto_nap(self):
        poses, sounds = [], []
        eyes = RGBEyesController(enable_hw=False)
        life = LifeEngine(
            pose_fn=lambda **kw: poses.append(kw),
            sfx_fn=lambda name: sounds.append(name),
            eyes=eyes,
            nap_timeout_s=30.0,
        )
        self.assertEqual(life.state, "SLEEPY")
        life.notify_interaction("wake")
        self.assertEqual(life.state, "ALERT")
        self.assertIn("bark_happy", sounds)
        self.assertTrue(any(p.get("pitch", 0) < -0.1 for p in poses))

        # After 35s idle -> auto naps back to belly-resting SLEEPY
        ev = life.tick(now=life._last_interaction + 35.0)
        self.assertEqual(ev, "auto_nap")
        self.assertEqual(life.state, "SLEEPY")
        self.assertEqual(eyes.current_pattern, "breathe_blue")
        self.assertIn("yawn_sleepy", sounds)

    def test_ultrasonic_startle_and_petting_reflexes(self):
        poses, sounds = [], []
        eyes = RGBEyesController(enable_hw=False)
        life = LifeEngine(
            pose_fn=lambda **kw: poses.append(kw),
            sfx_fn=lambda name: sounds.append(name),
            eyes=eyes,
        )
        # Sudden hand < 10cm -> startled
        self.assertEqual(life.process_ultrasonic_distance(6.5, now=10.0), "startled")
        self.assertEqual(eyes.current_pattern, "curious_yellow")
        self.assertIn("startled_yip", sounds)

        # Gentle hand hovering 10..22cm for >= 0.6s after cooldown -> petted!
        self.assertIsNone(life.process_ultrasonic_distance(15.0, now=15.0))
        self.assertEqual(life.process_ultrasonic_distance(14.5, now=15.7), "petted")
        self.assertEqual(life.state, "PLAYFUL")
        self.assertEqual(eyes.current_pattern, "happy_green")
        self.assertIn("purr_happy", sounds)

    def test_busy_pauses_background_motion_and_reflexes(self):
        poses = []
        eyes = RGBEyesController(enable_hw=False)
        life = LifeEngine(pose_fn=lambda **kw: poses.append(kw), eyes=eyes, nap_timeout_s=30.0)
        life.notify_interaction("wake")
        poses.clear()
        life.set_busy(True)
        # Even after 40s, busy prevents auto-nap or background micro-motion from colliding with active tasks
        self.assertIsNone(life.tick(now=life._last_interaction + 40.0))
        self.assertEqual(poses, [])
        life.set_busy(False)
        # After clearing busy and waiting 15s idle, blink + curious tilt resume cleanly
        t_resume = life._last_micro_move + 15.0
        self.assertEqual(life.tick(now=t_resume), "blink")
        self.assertEqual(life.tick(now=t_resume + 0.5), "curious_tilt")
        self.assertEqual(len(poses), 1)


if __name__ == "__main__":
    unittest.main()
