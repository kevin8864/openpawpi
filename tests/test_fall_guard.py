import unittest
from autonomy.fall_guard import FallDetectorState, compute_tilt_deg


class TestFallGuard(unittest.TestCase):
    def test_compute_tilt_deg(self):
        self.assertLess(compute_tilt_deg(0.5, 0.0, 9.8), 5.0)
        self.assertGreater(compute_tilt_deg(9.8, 0.0, 0.2), 85.0)
        self.assertGreater(compute_tilt_deg(0.0, 0.0, -9.8), 175.0)

    def test_debounced_fall_and_recover(self):
        st = FallDetectorState(tilt_threshold_deg=50.0, sustain_s=0.8, recover_deg=25.0, cooldown_s=20.0)
        self.assertIsNone(st.update(5.0, now=0.0))
        self.assertIsNone(st.update(75.0, now=1.0))
        self.assertIsNone(st.update(78.0, now=1.5))
        self.assertEqual(st.update(80.0, now=1.9), "fallen")
        self.assertIsNone(st.update(82.0, now=2.5))
        self.assertEqual(st.update(8.0, now=3.5), "recovered")


if __name__ == "__main__":
    unittest.main()
