import json
import threading
import time
import unittest
import urllib.error
import urllib.request

from brain.fast_path import match_fast_action, match_mode_switch
from brain.mode_manager import ModeManager
from brain.web_chat import create_web_chat_server


class FakeProcess:
    def __init__(self, stubborn=False):
        self.stubborn = stubborn
        self.running = True
        self.terminated = False
        self.killed = False

    def poll(self):
        return None if self.running else 0

    def terminate(self):
        self.terminated = True
        if not self.stubborn:
            self.running = False

    def kill(self):
        self.killed = True
        self.running = False

    def wait(self, timeout=None):
        self.running = False
        return 0


class TestModeManager(unittest.TestCase):
    def test_stress_cycle_and_leases(self):
        events = []
        processes = []

        def spawn(cmd, **kwargs):
            p = FakeProcess()
            processes.append(p)
            return p

        mm = ModeManager(ar_cmd=["ar", "--port", "8088"], spawn_fn=spawn,
                         on_enter_companion=lambda: events.append("companion"),
                         on_enter_ar=lambda: events.append("ar"),
                         on_enter_remote=lambda: events.append("remote"))
        for _ in range(20):
            self.assertEqual(mm.switch_mode("ar_arena")["mode"], "ar_arena")
            self.assertFalse(mm.is_voice_motion_allowed())
            self.assertEqual(mm.switch_mode("stock_remote")["mode"], "stock_remote")
            self.assertFalse(mm.is_camera_allowed())
            self.assertEqual(mm.switch_mode("companion")["mode"], "companion")
        self.assertTrue(mm.get_status()["leases"]["servos"])
        self.assertEqual(len(processes), 20)

    def test_stubborn_ar_is_killed(self):
        proc = FakeProcess(stubborn=True)
        mm = ModeManager(ar_cmd=["ar"], spawn_fn=lambda cmd, **kwargs: proc, kill_timeout_s=0.03)
        mm.switch_mode("ar_arena")
        mm.switch_mode("companion")
        self.assertTrue(proc.terminated)
        self.assertTrue(proc.killed)
        self.assertEqual(mm.mode, "companion")

    def test_watchdog_recovers_after_crash(self):
        proc = FakeProcess()
        entered = []
        mm = ModeManager(ar_cmd=["ar"], spawn_fn=lambda cmd, **kwargs: proc,
                         on_enter_companion=lambda: entered.append(True))
        mm.switch_mode("ar_arena")
        proc.running = False
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline and mm.mode != "companion":
            time.sleep(0.03)
        self.assertEqual(mm.mode, "companion")
        self.assertFalse(mm.get_status()["ar_running"])
        self.assertTrue(entered)

    def test_voice_matching_and_motion_gate(self):
        self.assertEqual(match_mode_switch("please use AR mode"), "ar_arena")
        self.assertEqual(match_mode_switch("机甲模式"), "ar_arena")
        self.assertEqual(match_mode_switch("遥控模式"), "stock_remote")
        self.assertEqual(match_mode_switch("回到陪伴"), "companion")
        mm = ModeManager()
        mm.switch_mode("ar_arena")
        self.assertFalse(mm.is_voice_motion_allowed())
        mm.switch_mode("stock_remote")
        self.assertFalse(mm.is_voice_motion_allowed())
        self.assertIsNotNone(match_fast_action("往前走"))

    def test_web_mode_hw_and_snapshot_guard(self):
        proc = FakeProcess()
        mm = ModeManager(ar_cmd=["ar"], spawn_fn=lambda cmd, **kwargs: proc)
        eyes, sfx = [], []
        try:
            srv = create_web_chat_server("127.0.0.1", 0, mode_manager=mm,
                                        eyes_fn=eyes.append, sfx_fn=sfx.append,
                                        snapshot_fn=lambda lookup: b"jpg")
        except PermissionError:
            self.skipTest("sandbox does not permit localhost sockets")
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:%d" % srv.server_address[1]

        def request(path, payload=None):
            req = urllib.request.Request(base + path,
                data=None if payload is None else json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
                method="GET" if payload is None else "POST")
            return urllib.request.urlopen(req)

        try:
            self.assertEqual(json.loads(request("/api/mode").read())["mode"], "companion")
            request("/api/mode", {"mode": "ar_arena"}).read()
            self.assertEqual(json.loads(request("/api/hw/eyes", {"pattern": "red"}).read())["ok"], True)
            self.assertEqual(json.loads(request("/api/hw/sfx", {"sfx": "hit"}).read())["ok"], True)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                request("/api/snapshot")
            self.assertEqual(ctx.exception.code, 409)
            self.assertEqual(eyes, ["red"])
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
