"""Unit tests for local speaker voiceprint recognition (audio/voice_registry.py)."""
import base64
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audio.voice_registry import EMBEDDING_DIM, VoiceRegistry, extract_voiceprint
from brain.mic_input import encode_wav_bytes, listen_once
from mcp_server.backends import MockRobotBackend
from mcp_server.server import Server


def _synth_voice(f0: float, harmonics: tuple[float, ...], seconds: float = 0.6, sr: int = 16000) -> bytes:
    n = int(sr * seconds)
    buf = bytearray()
    for i in range(n):
        t = i / sr
        val = sum(amp * math.sin(2.0 * math.pi * f0 * (k + 1) * t) for k, amp in enumerate(harmonics))
        s = max(-1.0, min(1.0, val * 0.45))
        buf.extend(struct.pack("<h", int(s * 32767)))
    return encode_wav_bytes(bytes(buf), sr)


class TestVoiceRegistry(unittest.TestCase):
    def test_extract_enroll_and_discriminate_speakers(self):
        dad_wav = _synth_voice(115.0, (1.0, 0.7, 0.4, 0.2))
        dad_wav2 = _synth_voice(120.0, (1.0, 0.65, 0.42, 0.22))
        kid_wav = _synth_voice(310.0, (0.5, 1.0, 0.8, 0.6, 0.3))

        emb = extract_voiceprint(dad_wav)
        self.assertEqual(len(emb), EMBEDDING_DIM)

        with tempfile.TemporaryDirectory() as td:
            reg = VoiceRegistry(Path(td) / "voices", threshold=0.80)
            r1 = reg.enroll("Alex", dad_wav, role="parent", preferred_language="zh")
            self.assertTrue(r1["ok"])
            self.assertEqual(r1["samples"], 1)
            r2 = reg.enroll("Alex", dad_wav2, role="parent", preferred_language="zh")
            self.assertEqual(r2["samples"], 2)
            reg.enroll("Sam", kid_wav, role="kid", preferred_language="en")

            # Reload from disk and verify recognition
            reg2 = VoiceRegistry(Path(td) / "voices", threshold=0.80)
            m_dad = reg2.recognize(dad_wav)
            m_kid = reg2.recognize(kid_wav)
            self.assertTrue(m_dad["recognized"])
            self.assertEqual(m_dad["name"], "Alex")
            self.assertEqual(m_dad["preferred_language"], "zh")
            self.assertTrue(m_kid["recognized"])
            self.assertEqual(m_kid["name"], "Sam")
            self.assertEqual(m_kid["preferred_language"], "en")
            self.assertTrue(reg2.remove("Sam"))
            self.assertEqual(len(reg2.list_speakers()), 1)

    def test_corrupt_registry_is_backed_up(self):
        with tempfile.TemporaryDirectory() as td:
            vdir = Path(td) / "voices"
            vdir.mkdir()
            (vdir / "registry.json").write_text("{corrupt", encoding="utf-8")
            reg = VoiceRegistry(vdir)
            self.assertEqual(reg.list_speakers(), [])
            self.assertTrue((vdir / "registry.json.corrupt").exists())

    def test_mcp_voice_tools_and_listen_once_tagging(self):
        wav = _synth_voice(130.0, (1.0, 0.6, 0.3))
        b64 = base64.b64encode(wav).decode()
        with tempfile.TemporaryDirectory() as td:
            server = Server(MockRobotBackend(), workspace_dir=td)
            tools = {t["name"] for t in server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
            self.assertTrue({"puppy_enroll_voice", "puppy_recognize_voice", "puppy_list_voices"}.issubset(tools))

            en = server.handle(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "puppy_enroll_voice", "arguments": {"name": "张爷爷", "role": "grandparent", "preferred_language": "zh", "wav_base64": b64}},
                }
            )
            self.assertTrue(json.loads(en["result"]["content"][0]["text"])["ok"])

            rec = server.handle(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "puppy_recognize_voice", "arguments": {"wav_base64": b64}},
                }
            )
            rec_data = json.loads(rec["result"]["content"][0]["text"])
            self.assertTrue(rec_data["recognized"])
            self.assertEqual(rec_data["name"], "张爷爷")

            # Verify listen_once injects speaker prefix
            router = type("R", (), {"gemini_key": "k", "gemini_model": "gemini-3.5-flash-lite"})()
            with patch("brain.mic_input.record_wav_push_to_talk", return_value=wav), \
                 patch("brain.mic_input.transcribe_wav_gemini", return_value=("今天天气怎么样", "gemini-3.5-flash-lite")), \
                 patch("builtins.print"):
                tagged = listen_once(router, lambda _: "", voice_registry=server.voice_registry)
            self.assertIn("[Speaker: 张爷爷, role: grandparent, preferred_language: zh]", tagged)
            self.assertIn("今天天气怎么样", tagged)


if __name__ == "__main__":
    unittest.main()
