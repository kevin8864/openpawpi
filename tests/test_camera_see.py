"""Unit tests for --camera mode and puppy_see multimodal vision MCP tool."""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))

from mcp_server.backends import MockRobotBackend
from mcp_server.server import Server
from vision.scene import describe_frame_gemini


class _FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class TestCameraSee(unittest.TestCase):
    def test_puppy_see_listed_and_handles_mock_frame(self):
        server = Server(MockRobotBackend(), camera_mode="mock")
        tools = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertIn("puppy_see", names)

        res = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "puppy_see", "arguments": {"question": "What do you see?"}},
            }
        )
        data = json.loads(res["result"]["content"][0]["text"])
        self.assertTrue(data["ok"])
        self.assertEqual(data["mode"], "mock")

    def test_describe_frame_gemini_separates_parts_and_retries_404(self):
        captured_payloads = []

        def fake_urlopen(req, timeout=20.0, context=None):
            captured_payloads.append(json.loads(req.data.decode()))
            if "old-model" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))
            return _FakeResp({"candidates": [{"content": {"parts": [{"text": "A friendly person waving."}]}}]})

        with patch("vision.scene.urllib.request.urlopen", side_effect=fake_urlopen), \
             patch("brain.router.discover_latest_gemini_flash", return_value="gemini-3.8-flash"):
            out = describe_frame_gemini(b"\xff\xd8\xff\xe0fakejpeg", "Who is there?", "test-key", "old-model")

        self.assertTrue(out["ok"])
        self.assertEqual(out["mode"], "live")
        self.assertEqual(out["model"], "gemini-3.8-flash")
        self.assertEqual(out["description"], "A friendly person waving.")
        parts = captured_payloads[0]["contents"][0]["parts"]
        self.assertEqual(len(parts), 2)
        self.assertIn("text", parts[0])
        self.assertIn("inline_data", parts[1])

    def test_describe_frame_missing_key_and_http_error(self):
        out = describe_frame_gemini(b"\xff\xd8\xff\xe0fakejpeg", "Look", api_key="")
        self.assertFalse(out["ok"])
        self.assertIn("GEMINI_API_KEY", out["error"])

        http_err = urllib.error.HTTPError("https://example.com", 500, "Server Error", {}, io.BytesIO(b""))
        with patch("vision.scene.urllib.request.urlopen", side_effect=http_err):
            out2 = describe_frame_gemini(b"\xff\xd8\xff\xe0fakejpeg", "Look", api_key="k")
        self.assertFalse(out2["ok"])
        self.assertIn("500", out2["error"])


if __name__ == "__main__":
    unittest.main()
