import io
import unittest
import wave
from pathlib import Path
import tempfile

import numpy as np

from brain.local_stt import LocalSherpaSTT, find_sensevoice_files, wav_bytes_to_float32


def _make_wav(duration_s: float = 0.5, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        samples = (np.sin(np.linspace(0, 20.0, int(sr * duration_s))) * 5000).astype(np.int16)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


class TestLocalSTT(unittest.TestCase):
    def test_wav_bytes_to_float32(self):
        wav = _make_wav(0.3, 16000)
        arr, sr = wav_bytes_to_float32(wav)
        self.assertEqual(sr, 16000)
        self.assertEqual(len(arr), 4800)
        self.assertLessEqual(float(np.max(np.abs(arr))), 1.0)

    def test_missing_model_graceful_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(find_sensevoice_files(Path(td)))
            stt = LocalSherpaSTT(model_dir=Path(td))
            self.assertFalse(stt.is_available())
            txt, ms = stt.transcribe(_make_wav(0.3))
            self.assertEqual(txt, "")
            self.assertEqual(ms, 0.0)


if __name__ == "__main__":
    unittest.main()
