import json
import threading
import unittest
import urllib.request

from autonomy.life_engine import LifeEngine, RGBEyesController
from brain.web_chat import create_web_chat_server


class _FakeMCP:
    def __init__(self):
        self.calls = []

    def call(self, name, args):
        self.calls.append((name, args))
        if name == "puppy_get_status":
            return {"battery_v": 7.92, "posture": "stand"}
        return {"ok": True}

    def tools(self):
        return []


class _FakeBridge:
    def __init__(self):
        self.speaker = lambda m: None

    def run_turn(self, text, tools=None):
        reply = f"汪，收到：{text}"
        self.speaker(reply)
        return type("Res", (), {"content": reply})()


class TestWebChat(unittest.TestCase):
    def setUp(self):
        self.mcp = _FakeMCP()
        self.bridge = _FakeBridge()
        self.life = LifeEngine(eyes=RGBEyesController(enable_hw=False))
        self.spoken = []
        self.srv = create_web_chat_server(
            host="127.0.0.1",
            port=0,
            mcp=self.mcp,
            bridge=self.bridge,
            life=self.life,
            speaker=lambda m: self.spoken.append(m),
            snapshot_fn=lambda lookup: b"\xff\xd8\xff\xe0FAKEJPEG" if lookup else b"\xff\xd8\xff\xe0NORMAL",
        )
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_html_status_snapshot_and_chat(self):
        # 1. Mobile PWA HTML
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as r:
            html = r.read().decode("utf-8")
            self.assertIn("OpenPawPi Chat", html)

        # 2. Status endpoint
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/status") as r:
            st = json.loads(r.read().decode("utf-8"))
            self.assertTrue(st["ok"])
            self.assertAlmostEqual(st["battery_v"], 7.92, places=2)

        # 3. Snapshot endpoint
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/snapshot?lookup=1") as r:
            self.assertEqual(r.read(), b"\xff\xd8\xff\xe0FAKEJPEG")

        # 4. Fast-path command (silent by default)
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/chat",
            data=json.dumps({"text": "站起来", "speak": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            res = json.loads(r.read().decode("utf-8"))
            self.assertTrue(res["ok"])
            self.assertTrue(res["fast_path"])
            self.assertEqual(self.spoken, [])

        # 5. Full LLM bridge turn with speak=True
        req2 = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/chat",
            data=json.dumps({"text": "今天天气怎么样", "speak": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2) as r:
            res2 = json.loads(r.read().decode("utf-8"))
            self.assertTrue(res2["ok"])
            self.assertFalse(res2["fast_path"])
            self.assertIn("今天天气怎么样", res2["reply"])
            self.assertEqual(len(self.spoken), 1)

    def test_auto_white_balance_button_and_api(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as r:
            html = r.read().decode("utf-8")
            self.assertIn("Auto WB", html)
            self.assertIn("自动白平衡", html)
            self.assertNotIn("label: '📸 Look Up'", html)

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/camera/wb",
            data=json.dumps({}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            res = json.loads(r.read().decode("utf-8"))
            self.assertTrue(res["ok"])
            self.assertTrue(res["awb_enabled"])
            self.assertTrue(res["can_snapshot"])



if __name__ == "__main__":
    unittest.main()
