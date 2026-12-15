"""Zero-dependency cyber-puppy non-verbal vocal SFX (happy bark, purr, sleepy yawn, startled yip)."""
from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Optional

DEFAULT_SFX_DIR = Path(__file__).resolve().parents[1] / "workspace" / "audio" / "sfx"


def _write_wav(path: Path, samples: list[int], sr: int = 16000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


def _synth_sweep(sr: int, dur_s: float, f0: float, f1: float, amp: float = 0.32, vibrato_hz: float = 0.0) -> list[int]:
    n = int(sr * dur_s)
    out: list[int] = []
    phase = 0.0
    for i in range(n):
        p = i / max(1, n - 1)
        # Smooth attack/decay envelope
        env = math.sin(math.pi * min(1.0, p / 0.15) * 0.5) if p < 0.15 else (math.cos(math.pi * ((p - 0.15) / 0.85) * 0.5) ** 1.4)
        freq = f0 + (f1 - f0) * p
        if vibrato_hz > 0:
            freq += 18.0 * math.sin(2.0 * math.pi * vibrato_hz * (i / sr))
        phase += 2.0 * math.pi * freq / sr
        val = (math.sin(phase) + 0.35 * math.sin(2.0 * phase)) * env * amp
        out.append(max(-32767, min(32767, int(val * 32767))))
    return out


def ensure_dog_sfx(sfx_dir: Optional[Path] = None) -> dict[str, Path]:
    """Generate crisp, adorable cyber-puppy WAV clips once (0ms runtime playback, zero deps)."""
    sdir = Path(sfx_dir) if sfx_dir else DEFAULT_SFX_DIR
    sr = 16000
    specs = {
        # Cheerful double-chirp puppy bark ("woof-woof!")
        "bark_happy": _synth_sweep(sr, 0.12, 420, 680, 0.35) + [0] * int(sr * 0.06) + _synth_sweep(sr, 0.14, 460, 760, 0.38),
        # Gentle affectionate purr/hum when petted
        "purr_happy": _synth_sweep(sr, 0.42, 260, 340, 0.24, vibrato_hz=14.0),
        # Soft sleepy yawn before lying down to nap
        "yawn_sleepy": _synth_sweep(sr, 0.55, 520, 210, 0.22),
        # Cute startled yip when hand suddenly appears < 10cm
        "startled_yip": _synth_sweep(sr, 0.15, 580, 960, 0.34),
    }
    paths: dict[str, Path] = {}
    for name, pcm in specs.items():
        p = sdir / f"{name}.wav"
        if not p.is_file() or p.stat().st_size < 1000:
            _write_wav(p, pcm, sr=sr)
        paths[name] = p
    return paths


def play_dog_sfx(name: str, sfx_dir: Optional[Path] = None, platform_name: Optional[str] = None, runner=subprocess.run) -> bool:
    """Play a pre-generated cyber-puppy sound effect in 0ms (skips cleanly if dog is already speaking)."""
    import platform as _plat
    from .fast_tts import AUDIO_PLAY_LOCK
    paths = ensure_dog_sfx(sfx_dir)
    wav = paths.get(name)
    if not wav or not wav.is_file():
        return False
    plat = (platform_name or _plat.system()).lower()
    player = (
        shutil.which("afplay")
        if plat == "darwin"
        else (shutil.which("paplay") or shutil.which("aplay") or shutil.which("ffplay"))
    )
    if not player:
        return False
    if not AUDIO_PLAY_LOCK.acquire(blocking=False):
        return False
    try:
        cmd = [player, str(wav)]
        if Path(player).name == "ffplay":
            cmd = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", str(wav)]
        runner(cmd, check=True, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        AUDIO_PLAY_LOCK.release()
