"""Ultra-fast offline bilingual (ZH+EN) local STT powered by Sherpa-ONNX SenseVoice-Small INT8 (~150ms on Pi 5)."""
from __future__ import annotations

import io
import os
import threading
import time
import wave
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

DEFAULT_SHERPA_DIR = Path(__file__).resolve().parents[1] / "workspace" / "models" / "sherpa"


def wav_bytes_to_float32(wav_bytes: bytes) -> Tuple[np.ndarray, int]:
    """Decode mono 16-bit PCM WAV bytes to float32 [-1.0, 1.0] array and sample rate."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        frames = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1)
    return pcm, sr


def find_sensevoice_files(model_dir: Optional[Path] = None) -> Optional[Tuple[Path, Path]]:
    """Locate (model.int8.onnx or model.onnx, tokens.txt) inside workspace/models/sherpa."""
    env_dir = os.getenv("OPENPAWPI_SHERPA_DIR", "").strip()
    root = Path(env_dir) if env_dir else (Path(model_dir) if model_dir else DEFAULT_SHERPA_DIR)
    if not root.is_dir():
        return None
    for cand_dir in [root] + [p for p in sorted(root.iterdir()) if p.is_dir()]:
        tokens = cand_dir / "tokens.txt"
        if not tokens.is_file():
            continue
        for model_name in ("model.int8.onnx", "model.onnx"):
            m = cand_dir / model_name
            if m.is_file():
                return m, tokens
    return None


class LocalSherpaSTT:
    """Thread-safe persistent SenseVoice-Small INT8 offline recognizer (ZH+EN, <200ms on Pi 5)."""

    def __init__(self, model_dir: Optional[Path] = None, num_threads: int = 4):
        self.model_dir = model_dir or DEFAULT_SHERPA_DIR
        self.num_threads = num_threads
        self._lock = threading.Lock()
        self._recognizer = None
        self._unavailable = False

    def is_available(self) -> bool:
        if self._recognizer is not None:
            return True
        if self._unavailable:
            return False
        return find_sensevoice_files(self.model_dir) is not None

    def _ensure_loaded(self) -> bool:
        if self._recognizer is not None:
            return True
        if self._unavailable:
            return False
        found = find_sensevoice_files(self.model_dir)
        if found is None:
            return False
        model_path, tokens_path = found
        try:
            import sherpa_onnx
            lang_env = os.getenv("OPENPAWPI_LANG", "").strip().lower()
            sv_lang = "en" if lang_env.startswith("en") else ("zh" if lang_env.startswith("zh") else "")
            self._recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=str(model_path),
                tokens=str(tokens_path),
                num_threads=self.num_threads,
                language=sv_lang,
                use_itn=True,
                debug=False,
            )
            return True
        except Exception:
            self._unavailable = True
            return False

    def transcribe(self, wav_bytes: bytes) -> Tuple[str, float]:
        """Return (transcript, elapsed_ms). Returns ('', 0.0) if local STT unavailable."""
        if not wav_bytes:
            return "", 0.0
        with self._lock:
            if not self._ensure_loaded() or self._recognizer is None:
                return "", 0.0
            t0 = time.perf_counter()
            samples, sr = wav_bytes_to_float32(wav_bytes)
            if len(samples) < int(sr * 0.15):
                return "", 0.0
            stream = self._recognizer.create_stream()
            stream.accept_waveform(sr, samples)
            self._recognizer.decode_stream(stream)
            text = (getattr(stream.result, "text", "") or "").strip()
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return text, ms


_GLOBAL_STT: Optional[LocalSherpaSTT] = None


def transcribe_wav_local(wav_bytes: bytes, model_dir: Optional[Path] = None) -> Tuple[str, float]:
    """Module-level singleton local STT helper (~150ms on Pi 5, zero network)."""
    global _GLOBAL_STT
    if model_dir is not None:
        return LocalSherpaSTT(model_dir=model_dir).transcribe(wav_bytes)
    if _GLOBAL_STT is None:
        _GLOBAL_STT = LocalSherpaSTT()
    return _GLOBAL_STT.transcribe(wav_bytes)
