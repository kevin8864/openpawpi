"""Unit tests for Gemini auto-model discovery and 404 fallback recovery."""
import io
import json
import os
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))

from brain.router import HybridLLMRouter, discover_latest_gemini_flash


class _FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class TestAutoModelDiscovery(unittest.TestCase):
    def test_picks_highest_stable_flash_version(self):
        models_payload = {
            "models": [
                {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.10-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4.0-flash-tts", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4.0-flash-image", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4.0-flash-preview", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4.0-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-flash-latest", "supportedGenerationMethods": ["generateContent"]},
            ]
        }
        with patch("brain.router.urllib.request.urlopen", return_value=_FakeResp(models_payload)):
            self.assertEqual(discover_latest_gemini_flash("test-key"), "gemini-3.10-flash")

    def test_router_recovers_from_404_via_discovery(self):
        calls = []

        def fake_post(self_router, url, payload, headers=None):
            calls.append(payload.get("model"))
            if payload.get("model") == "gemini-2.5-flash":
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b"deprecated"))
            return {"choices": [{"message": {"content": "hello from 3.10"}}]}

        with patch.dict(os.environ, {"GEMINI_API_KEY": "k", "GEMINI_MODEL": "gemini-2.5-flash"}, clear=False), \
             patch.object(HybridLLMRouter, "_post", fake_post), \
             patch("brain.router.discover_latest_gemini_flash", return_value="gemini-3.10-flash"):
            router = HybridLLMRouter()
            res = router.complete([{"role": "user", "content": "hi"}])
            self.assertEqual(res.provider, "gemini")
            self.assertEqual(res.model, "gemini-3.10-flash")
            self.assertEqual(router.gemini_model, "gemini-3.10-flash")
            self.assertEqual(calls, ["gemini-2.5-flash", "gemini-3.10-flash"])

    def test_router_falls_back_to_ollama_if_discovery_raises(self):
        def fake_post(self_router, url, payload, headers=None):
            if "generativelanguage" in url:
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b"deprecated"))
            return {"message": {"content": "ollama ok"}}

        with patch.dict(os.environ, {"GEMINI_API_KEY": "k", "GEMINI_MODEL": "gemini-2.5-flash"}, clear=False), \
             patch.object(HybridLLMRouter, "_post", fake_post), \
             patch("brain.router.discover_latest_gemini_flash", side_effect=RuntimeError("network down")):
            router = HybridLLMRouter()
            res = router.complete([{"role": "user", "content": "hi"}])
            self.assertEqual(res.provider, "ollama")
            self.assertEqual(res.content, "ollama ok")
            self.assertIn("network down", res.fallback_reason)


if __name__ == "__main__":
    unittest.main()
