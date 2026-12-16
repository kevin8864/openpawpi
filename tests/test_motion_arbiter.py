import unittest

from autonomy.battery_guard import BatteryGuard
from autonomy.life_engine import RGBEyesController
from autonomy.motion_arbiter import MotionArbiter, Posture


class TestMotionArbiter(unittest.TestCase):
    def test_safety_preempts_and_latches(self):
        events = []
        arb = MotionArbiter(lambda **kw: events.append(("pose", kw)), lambda name, *a, **kw: events.append(("action", name)), lambda: events.append(("stop",)), sleep_fn=lambda _: None)
        epoch = arb.current_epoch
        self.assertTrue(arb.run_life_pose(epoch, pitch=0.1))
        arb.emergency_stop()
        self.assertEqual(events[-1][0], "stop")
        self.assertEqual(arb.posture, Posture.STANDING)
        self.assertFalse(arb.run_user_action("wave"))
        self.assertFalse(arb.run_life_pose(epoch, pitch=0.2))
        arb.clear_safety()
        self.assertTrue(arb.run_user_action("wave"))

    def test_stale_life_epoch_is_dropped(self):
        poses = []
        arb = MotionArbiter(lambda **kw: poses.append(kw), lambda *_a, **_kw: None, lambda: None, sleep_fn=lambda _: None)
        epoch = arb.current_epoch
        arb.set_paused(True)
        self.assertFalse(arb.run_life_pose(epoch, pitch=0.1))
        self.assertEqual(poses, [])

    def test_lying_user_action_stands_and_uses_duration_plus_settle(self):
        events, sleeps = [], []
        arb = MotionArbiter(lambda **kw: events.append(("pose", kw)), lambda name: events.append(("action", name)), lambda: None, sleep_fn=sleeps.append)
        arb.posture = Posture.LYING
        self.assertTrue(arb.run_user_action("wave"))
        self.assertEqual(events[0][1]["run_time"], 500)
        self.assertEqual(events[1], ("action", "wave"))
        self.assertEqual(sleeps, [0.3, 4.0])


class TestBatteryGuard(unittest.TestCase):
    def test_debounce_stock_remote_and_idempotence(self):
        now = [0.0]
        voltage = [6.6]
        warnings, lies, shutdowns = [], [], []
        guard = BatteryGuard(lambda: voltage[0], warnings.append, lambda: shutdowns.append(1), lambda: lies.append(1), lambda: True, clock_fn=lambda: now[0])
        guard.check()
        now[0] = 1.0
        voltage[0] = 7.2
        guard.check()
        self.assertEqual((warnings, shutdowns), ([], []))
        voltage[0] = 6.6
        now[0] = 2.0
        guard.check()
        now[0] = 5.0
        guard.check()
        self.assertEqual(len(warnings), 1)
        self.assertEqual(lies, [])
        self.assertEqual(len(shutdowns), 1)
        now[0] = 10.0
        guard.check()
        self.assertEqual(len(shutdowns), 1)


class _FakeBus:
    def close(self):
        pass


class TestEyesI2C(unittest.TestCase):
    def test_release_reacquire_cycle(self):
        eyes = RGBEyesController(enable_hw=False)
        for _ in range(20):
            eyes.release_i2c()
            eyes.reacquire_i2c()
        self.assertIsNone(eyes._bus)


if __name__ == "__main__":
    unittest.main()
