"""Unit tests for push-to-talk microphone input and Gemini audio transcription."""
import io
import json
import sys
import unittest
import urllib.error
import wave
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))

from brain.mic_input import encode_wav_bytes, listen_once, transcribe_wav_gemini


class _FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class TestMicInput(unittest.TestCase):
    def test_encode_wav_bytes(self):
        data = encode_wav_bytes(b"\x00\x00" * 160, sample_rate=16000)
        with wave.open(io.BytesIO(data)) as wf:
            self.assertEqual((wf.getnchannels(), wf.getsampwidth(), wf.getframerate()), (1, 2, 16000))
            self.assertEqual(wf.getnframes(), 160)

    def test_listen_once_text_exit_missing_key(self):
        router = type("R", (), {"gemini_key": "", "gemini_model": "gemini-3.8-flash"})()
        self.assertEqual(listen_once(router, lambda _: "hello"), "hello")
        self.assertIsNone(listen_once(router, lambda _: "exit"))
        with patch("builtins.print"):
            self.assertEqual(listen_once(router, lambda _: ""), "")

    def test_transcribe_success_and_404_retry(self):
        calls = []

        def fake_urlopen(req, timeout=20.0, context=None):
            calls.append(req.full_url)
            if "old-model" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))
            return _FakeResp({"candidates": [{"content": {"parts": [{"text": " hi puppy "}]}}]})

        with patch("brain.mic_input.urllib.request.urlopen", side_effect=fake_urlopen), \
             patch("brain.mic_input.discover_latest_gemini_flash", return_value="gemini-3.8-flash"):
            text, used = transcribe_wav_gemini(b"RIFF", "k", "old-model")
            self.assertEqual(text, "hi puppy")
            self.assertEqual(used, "gemini-3.8-flash")
            self.assertEqual(len(calls), 2)

    def test_listen_once_recovers_from_http_error(self):
        router = type("R", (), {"gemini_key": "k", "gemini_model": "gemini-3.8-flash"})()
        http_err = urllib.error.HTTPError("https://example.com", 500, "Server Error", {}, io.BytesIO(b""))
        with patch("brain.mic_input.record_wav_push_to_talk", return_value=b"RIFF"), \
             patch("brain.mic_input.transcribe_wav_gemini", side_effect=http_err), \
             patch("builtins.print"):
            self.assertEqual(listen_once(router, lambda _: ""), "")


if __name__ == "__main__":
    unittest.main()
