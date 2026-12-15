"""Zero-dependency organic puppy vocal SFX (realistic happy bark, cozy purr/rumble, sleepy yawn-sigh, startled yip, soft snore)."""
from __future__ import annotations

import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Optional

DEFAULT_SFX_DIR = Path(__file__).resolve().parents[1] / "workspace" / "audio" / "sfx"
SFX_VERSION = "v2"


def _write_wav(path: Path, samples: list[int], sr: int = 16000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


def _lowpass(buf: list[float], alpha: float) -> list[float]:
    out: list[float] = []
    prev = 0.0
    for x in buf:
        prev = prev + alpha * (x - prev)
        out.append(prev)
    return out


def _float_to_pcm16(buf: list[float]) -> list[int]:
    return [max(-32767, min(32767, int(x * 32767.0))) for x in buf]


def _synth_breath_noise(sr: int, dur_s: float, seed: int, lp_alpha: float = 0.14) -> list[float]:
    rng = random.Random(seed)
    raw = [rng.uniform(-1.0, 1.0) for _ in range(int(sr * dur_s))]
    # Two-pole lowpass produces warm, organic breath/air texture (no harsh static hiss)
    return _lowpass(_lowpass(raw, lp_alpha), lp_alpha * 1.2)


def _synth_cozy_purr_rumble(sr: int = 16000) -> list[int]:
    """Warm, organic 2-breath puppy/cat contented rumble-purr (~1.1s): 26Hz soft flutter + low vocal resonance + breath."""
    dur_s = 1.10
    n = int(sr * dur_s)
    breath = _synth_breath_noise(sr, dur_s, seed=42, lp_alpha=0.10)
    out: list[float] = []
    phase1 = 0.0
    phase2 = 0.0
    for i in range(n):
        t = i / sr
        # Two gentle breath swells (inhale rumble + cozy exhale rumble)
        if t < 0.50:
            p = t / 0.50
            swell = math.sin(math.pi * p) ** 1.2
            f0 = 108.0 + 14.0 * math.sin(math.pi * p)
            flutter_hz = 25.0
        elif t < 0.58:
            swell = 0.08
            f0 = 100.0
            flutter_hz = 22.0
        else:
            p = (t - 0.58) / 0.52
            swell = (math.sin(math.pi * min(1.0, p)) ** 1.3) * 0.85
            f0 = 102.0 - 12.0 * p
            flutter_hz = 23.0
        # 24-26Hz organic throat flutter (amplitude modulation)
        flutter = 0.55 + 0.45 * math.sin(2.0 * math.pi * flutter_hz * t)
        phase1 += 2.0 * math.pi * f0 / sr
        phase2 += 2.0 * math.pi * (f0 * 2.0) / sr
        # Warm low vocal hum + soft breathy air
        voice = (0.62 * math.sin(phase1) + 0.24 * math.sin(phase2) + 0.08 * math.sin(phase1 * 3.0))
        val = (voice * 0.24 * flutter + breath[i] * 0.16) * swell
        out.append(val)
    return _float_to_pcm16(_lowpass(out, 0.35))


def _synth_sleepy_yawn(sr: int = 16000) -> list[int]:
    """Realistic sleepy puppy yawn + relaxed breathy sigh (~1.15s)."""
    dur_s = 1.15
    n = int(sr * dur_s)
    breath = _synth_breath_noise(sr, dur_s, seed=108, lp_alpha=0.13)
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / sr
        if t < 0.48:
            # Gentle rising sleepy whine / stretch inhale
            p = t / 0.48
            env = math.sin(math.pi * p * 0.5) ** 1.1
            freq = 240.0 + 170.0 * (p ** 0.85)
            air = 0.08
        else:
            # Long warm downward sigh ("aaaahhh...")
            p = (t - 0.48) / 0.67
            env = (math.cos(math.pi * min(1.0, p) * 0.5) ** 1.35)
            freq = 410.0 - 235.0 * (p ** 0.9) + 6.0 * math.sin(2.0 * math.pi * 6.5 * t)
            air = 0.20 * math.sin(math.pi * min(1.0, p))
        phase += 2.0 * math.pi * freq / sr
        # Warm formant-like harmonics (softer than a raw sine wave)
        vocal = (0.60 * math.sin(phase) + 0.25 * math.sin(2.0 * phase) + 0.10 * math.sin(3.0 * phase))
        out.append((vocal * 0.20 + breath[i] * air) * env)
    return _float_to_pcm16(_lowpass(out, 0.42))


def _synth_puppy_bark(sr: int = 16000, double: bool = True) -> list[int]:
    """Cute, organic small-puppy bark/yip with realistic chesty transient + breath burst."""
    def _one_woof(dur_s: float, f_start: float, f_peak: float, f_end: float, seed: int) -> list[float]:
        n = int(sr * dur_s)
        noise = _synth_breath_noise(sr, dur_s, seed=seed, lp_alpha=0.22)
        buf: list[float] = []
        phase = 0.0
        for i in range(n):
            p = i / max(1, n - 1)
            if p < 0.22:
                env = p / 0.22
                freq = f_start + (f_peak - f_start) * (p / 0.22)
            else:
                q = (p - 0.22) / 0.78
                env = (1.0 - q) ** 1.6
                freq = f_peak + (f_end - f_peak) * q
            phase += 2.0 * math.pi * freq / sr
            vocal = 0.55 * math.sin(phase) + 0.30 * math.sin(2.0 * phase) + 0.12 * math.sin(3.0 * phase)
            buf.append((vocal * 0.32 + noise[i] * 0.14) * env)
        return _lowpass(buf, 0.48)

    if double:
        b1 = _one_woof(0.13, 310, 560, 290, seed=7)
        gap = [0.0] * int(sr * 0.065)
        b2 = _one_woof(0.15, 340, 620, 300, seed=11)
        return _float_to_pcm16(b1 + gap + b2)
    # Startled little yip
    return _float_to_pcm16(_one_woof(0.16, 460, 820, 520, seed=19))


def ensure_dog_sfx(sfx_dir: Optional[Path] = None) -> dict[str, Path]:
    """Generate warm, organic cyber-puppy WAV clips once (0ms runtime playback, zero deps)."""
    sdir = Path(sfx_dir) if sfx_dir else DEFAULT_SFX_DIR
    ver_file = sdir / ".sfx_version"
    needs_regen = (not ver_file.is_file()) or (ver_file.read_text(encoding="utf-8", errors="ignore").strip() != SFX_VERSION)
    sr = 16000
    builders = {
        "bark_happy": lambda: _synth_puppy_bark(sr, double=True),
        "purr_happy": lambda: _synth_cozy_purr_rumble(sr),
        "yawn_sleepy": lambda: _synth_sleepy_yawn(sr),
        "startled_yip": lambda: _synth_puppy_bark(sr, double=False),
    }
    paths: dict[str, Path] = {}
    for name, fn in builders.items():
        p = sdir / f"{name}.wav"
        if needs_regen or not p.is_file() or p.stat().st_size < 1000:
            _write_wav(p, fn(), sr=sr)
        paths[name] = p
    if needs_regen:
        sdir.mkdir(parents=True, exist_ok=True)
        ver_file.write_text(SFX_VERSION, encoding="utf-8")
    return paths


def play_dog_sfx(name: str, sfx_dir: Optional[Path] = None, platform_name: Optional[str] = None, runner=subprocess.run) -> bool:
    """Play a pre-generated organic puppy sound effect in 0ms (skips cleanly if dog is already speaking)."""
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
