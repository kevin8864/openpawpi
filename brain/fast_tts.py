"""Ultra-low-latency local TTS: 0ms WAV phrase cache + offline Piper ONNX TTS (~150ms on Pi 5)."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Iterable, Optional

# Global reentrant speaker lock so main voice, FallGuard, BatteryAlert, and SFX never talk over each other!
AUDIO_PLAY_LOCK = threading.RLock()

DEFAULT_CACHE_DIR = Path(__file__).resolve().parents[1] / "workspace" / "audio" / "tts_cache"
DEFAULT_PIPER_DIR = Path(__file__).resolve().parents[1] / "workspace" / "models" / "piper"

PREWARM_PHRASES = (
    "汪！我在呢，请说！",
    "好的，我先趴着休息啦，有事随时叫我！",
    "站好啦！",
    "好嘞，坐下啦！",
    "趴好啦！",
    "来啦，往前走！",
    "倒车请注意！",
    "左转！",
    "右转！",
    "已停住！",
    "哈喽，挥挥手！",
    "握手好朋友！",
    "汪，鞠个躬！",
    "收到！",
    "声音调大啦！",
    "声音调小啦！",
    "汪！我摔倒啦，已经停住腿了，快扶我起来吧！",
    "谢谢扶我起来，我又满血复活啦！",
)


def _clean_text(text: str) -> str:
    cleaned = re.sub(r"[\*`_~#\[\]（）()【】<>]", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def cache_key_path(text: str, cache_dir: Optional[Path] = None) -> Path:
    cdir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
    digest = hashlib.md5(_clean_text(text).encode("utf-8")).hexdigest()[:16]
    return cdir / f"{digest}.wav"


def find_piper_model(is_zh: bool, piper_dir: Optional[Path] = None) -> Optional[Path]:
    env_key = "OPENPAWPI_PIPER_MODEL_ZH" if is_zh else "OPENPAWPI_PIPER_MODEL_EN"
    env_path = os.getenv(env_key, "").strip()
    if env_path and Path(env_path).is_file():
        return Path(env_path)
    pdir = Path(piper_dir) if piper_dir else DEFAULT_PIPER_DIR
    if not pdir.is_dir():
        return None
    # Strictly match language: NEVER feed English text into a Chinese-only Piper voice!
    pat = "*zh*.onnx" if is_zh else "*en*.onnx"
    matches = sorted(pdir.glob(pat))
    return matches[0] if matches else None


def play_wav_file(wav_path: Path, platform_name: str, runner=subprocess.run) -> bool:
    if not wav_path.is_file():
        return False
    player = (
        shutil.which("afplay")
        if platform_name == "darwin"
        else (shutil.which("paplay") or shutil.which("aplay") or shutil.which("ffplay"))
    )
    if not player:
        return False
    cmd = [player, str(wav_path)]
    if Path(player).name == "ffplay":
        cmd = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", str(wav_path)]
    try:
        runner(cmd, check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def speak_cached_wav(text: str, platform_name: str, cache_dir: Optional[Path] = None, runner=subprocess.run) -> bool:
    """0ms instant playback when phrase WAV is already cached locally."""
    cleaned = _clean_text(text)
    if not cleaned:
        return True
    wav = cache_key_path(cleaned, cache_dir)
    if wav.is_file() and wav.stat().st_size > 1000:
        return play_wav_file(wav, platform_name, runner=runner)
    return False


def synthesize_piper_wav(
    text: str,
    out_wav: Path,
    piper_dir: Optional[Path] = None,
    runner=subprocess.run,
) -> bool:
    """Synthesize WAV locally using offline Piper ONNX (~150ms on Pi 5 CPU)."""
    cleaned = _clean_text(text)
    if not cleaned:
        return False
    piper_bin = os.getenv("OPENPAWPI_PIPER_BIN") or shutil.which("piper")
    if not piper_bin or not Path(piper_bin).is_file():
        # Also check ~/openpawpi/workspace/models/piper/piper/piper
        cand = (Path(piper_dir) if piper_dir else DEFAULT_PIPER_DIR) / "piper" / "piper"
        if cand.is_file():
            piper_bin = str(cand)
        else:
            return False
    is_zh = bool(re.search(r"[\u4e00-\u9fff]", cleaned))
    model = find_piper_model(is_zh=is_zh, piper_dir=piper_dir)
    if model is None:
        return False
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    try:
        runner(
            [piper_bin, "--model", str(model), "--output_file", str(out_wav)],
            input=cleaned.encode("utf-8"),
            check=True,
            timeout=15,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_wav.is_file() and out_wav.stat().st_size > 1000
    except (OSError, subprocess.SubprocessError):
        return False


def speak_fast_local(
    text: str,
    platform_name: str,
    cache_dir: Optional[Path] = None,
    piper_dir: Optional[Path] = None,
    runner=subprocess.run,
) -> bool:
    """Try 0ms cached WAV first, then offline Piper ONNX (~150ms) and auto-cache short phrases."""
    cleaned = _clean_text(text)
    if not cleaned:
        return True
    # 1. Instant 0ms local WAV cache hit
    if speak_cached_wav(cleaned, platform_name, cache_dir=cache_dir, runner=runner):
        return True
    # 2. Local offline Piper ONNX synthesis (~150ms)
    wav = cache_key_path(cleaned, cache_dir)
    should_keep = len(cleaned) <= 32
    if synthesize_piper_wav(cleaned, wav, piper_dir=piper_dir, runner=runner):
        ok = play_wav_file(wav, platform_name, runner=runner)
        if not should_keep:
            try:
                wav.unlink(missing_ok=True)
            except OSError:
                pass
        return ok
    return False


def prewarm_phrase_cache(
    phrases: Iterable[str] = PREWARM_PHRASES,
    cache_dir: Optional[Path] = None,
    piper_dir: Optional[Path] = None,
) -> int:
    """Pre-synthesize common short replies into local WAV cache for 0ms runtime playback."""
    count = 0
    for phrase in phrases:
        wav = cache_key_path(phrase, cache_dir)
        if wav.is_file() and wav.stat().st_size > 1000:
            count += 1
            continue
        if synthesize_piper_wav(phrase, wav, piper_dir=piper_dir):
            count += 1
    return count
