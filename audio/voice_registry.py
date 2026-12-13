"""Lightweight local speaker voiceprint registry (privacy-first: embeddings only, no raw audio stored)."""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import struct
import sys
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

EMBEDDING_DIM = 24
DEFAULT_THRESHOLD = 0.88


def _decode_wav_mono(wav_bytes: bytes) -> tuple[List[float], int]:
    """Decode 16-bit PCM WAV bytes into normalized float samples in [-1.0, 1.0]."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sampwidth != 2 or not raw:
        return [], sample_rate
    count = len(raw) // 2
    ints = struct.unpack(f"<{count}h", raw)
    if channels > 1:
        ints = ints[::channels]
    return [x / 32768.0 for x in ints], sample_rate


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12 or not math.isfinite(norm):
        return [0.0] * len(vec)
    return [v / norm for v in vec]


def extract_voiceprint(wav_bytes: bytes) -> List[float]:
    """Extract a 24-dim L2-normalized acoustic voiceprint from WAV bytes (pure stdlib + optional numpy)."""
    if not wav_bytes:
        raise ValueError("empty audio sample")
    samples, sr = _decode_wav_mono(wav_bytes)
    if len(samples) < 256:
        raise ValueError("audio sample too short for voiceprint extraction")

    # Trim leading/trailing silence (energy gate)
    frame_len = max(256, int(sr * 0.025))
    hop = max(128, frame_len // 2)
    voiced: List[List[float]] = []
    rms_values: List[float] = []
    for start in range(0, len(samples) - frame_len + 1, hop):
        frame = samples[start : start + frame_len]
        rms = math.sqrt(sum(x * x for x in frame) / frame_len)
        rms_values.append(rms)
        if rms > 0.01:
            voiced.append(frame)
    if not voiced:
        voiced = [samples[i : i + frame_len] for i in range(0, len(samples) - frame_len + 1, hop)][:32]
    if not voiced:
        raise ValueError("no valid audio frames")

    # 16 log-spaced spectral band energies (100Hz .. min(4000Hz, sr/2))
    band_energies = [0.0] * 16
    zcr_sum = 0.0
    pitch_lags: List[float] = []
    centroid_sum = 0.0
    rolloff_sum = 0.0

    try:
        import numpy as np
        use_np = True
    except Exception:
        use_np = False

    max_freq = min(4000.0, sr / 2.0)
    edges = [100.0 * ((max_freq / 100.0) ** (k / 16.0)) for k in range(17)]
    min_lag = max(1, int(sr / 450.0))  # ~450Hz max F0 (kids)
    max_lag = min(frame_len - 1, int(sr / 70.0))  # ~70Hz min F0 (deep male)

    sampled_frames = voiced[:120]
    for frame in sampled_frames:
        # Zero-crossing rate
        zcr_sum += sum(1 for i in range(1, len(frame)) if (frame[i - 1] >= 0) != (frame[i] >= 0)) / len(frame)
        if use_np:
            arr = np.asarray(frame, dtype=np.float64)
            win = arr * np.hanning(len(arr))
            mag = np.abs(np.fft.rfft(win))
            freqs = np.fft.rfftfreq(len(arr), d=1.0 / sr)
            power = mag * mag + 1e-12
            total_p = float(np.sum(power))
            centroid_sum += float(np.sum(freqs * power) / total_p) / max_freq
            csum = np.cumsum(power)
            idx = int(np.searchsorted(csum, 0.85 * total_p))
            rolloff_sum += float(freqs[min(idx, len(freqs) - 1)]) / max_freq
            for b in range(16):
                mask = (freqs >= edges[b]) & (freqs < edges[b + 1])
                if np.any(mask):
                    band_energies[b] += math.log1p(float(np.mean(power[mask])) * 1000.0)
            # Autocorrelation pitch estimate
            if max_lag > min_lag:
                ac = np.correlate(arr, arr, mode="full")[len(arr) - 1 :]
                if ac[0] > 1e-9:
                    seg = ac[min_lag : max_lag + 1]
                    best_lag = int(np.argmax(seg)) + min_lag
                    if seg[best_lag - min_lag] > 0.25 * ac[0]:
                        pitch_lags.append(sr / float(best_lag))
        else:
            # Pure-stdlib Goertzel-style band energy fallback
            n = len(frame)
            for b in range(16):
                fc = 0.5 * (edges[b] + edges[b + 1])
                omega = 2.0 * math.pi * fc / sr
                re_v = sum(frame[i] * math.cos(omega * i) for i in range(0, n, 2))
                im_v = sum(frame[i] * math.sin(omega * i) for i in range(0, n, 2))
                band_energies[b] += math.log1p((re_v * re_v + im_v * im_v) / max(1, n))
            centroid_sum += 0.25
            rolloff_sum += 0.5

    nf = float(len(sampled_frames))
    bands = [e / nf for e in band_energies]
    band_mean = sum(bands) / 16.0
    bands = [b - band_mean for b in bands]  # channel-invariant relative spectral tilt

    mean_zcr = zcr_sum / nf
    mean_centroid = centroid_sum / nf
    mean_rolloff = rolloff_sum / nf
    if pitch_lags:
        pitch_lags.sort()
        med_f0 = pitch_lags[len(pitch_lags) // 2] / 300.0
        iqr_f0 = (pitch_lags[int(0.75 * (len(pitch_lags) - 1))] - pitch_lags[int(0.25 * (len(pitch_lags) - 1))]) / 150.0
        voiced_ratio = len(pitch_lags) / nf
    else:
        med_f0, iqr_f0, voiced_ratio = 0.5, 0.1, 0.0
    rms_mean = sum(rms_values) / max(1, len(rms_values))
    rms_std = math.sqrt(sum((r - rms_mean) ** 2 for r in rms_values) / max(1, len(rms_values)))
    low_high_ratio = (sum(bands[:6]) / 6.0) - (sum(bands[10:]) / 6.0)

    # 16 spectral bands + 8 prosodic/timbral descriptors = 24 dims
    vec = bands + [
        med_f0 * 2.5,
        iqr_f0,
        voiced_ratio,
        mean_zcr * 3.0,
        mean_centroid * 2.0,
        mean_rolloff * 2.0,
        low_high_ratio,
        min(1.0, rms_std * 5.0),
    ]
    return _l2_normalize(vec)


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


class VoiceRegistry:
    """Stores mathematical voiceprint embeddings in workspace/voices/registry.json (never raw audio)."""

    def __init__(self, voices_dir: Path | str = "workspace/voices", threshold: float = DEFAULT_THRESHOLD):
        self.voices_dir = Path(voices_dir)
        self.registry_path = self.voices_dir / "registry.json"
        self.threshold = threshold
        self._data = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.registry_path.exists():
            return {"version": 1, "dim": EMBEDDING_DIM, "speakers": {}}
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("speakers"), dict):
                return data
        except Exception:
            pass
        backup = self.registry_path.with_suffix(".json.corrupt")
        try:
            os.replace(self.registry_path, backup)
        except OSError:
            pass
        return {"version": 1, "dim": EMBEDDING_DIM, "speakers": {}}

    def _save(self) -> None:
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(self.voices_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_name, self.registry_path)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def enroll(
        self,
        name: str,
        wav_bytes: bytes,
        role: str = "guest",
        preferred_language: str = "",
        notes: str = "",
    ) -> Dict[str, Any]:
        clean_name = (name or "").strip()
        if not clean_name or clean_name.lower() == "unknown":
            raise ValueError("speaker name must be non-empty and not 'unknown'")
        vec = extract_voiceprint(wav_bytes)
        if len(vec) != EMBEDDING_DIM or any(not math.isfinite(x) for x in vec):
            raise ValueError("invalid voiceprint embedding")
        speakers = self._data.setdefault("speakers", {})
        existing = speakers.get(clean_name)
        if existing and isinstance(existing.get("embedding"), list) and len(existing["embedding"]) == EMBEDDING_DIM:
            count = int(existing.get("samples", 1))
            merged = [(existing["embedding"][i] * count + vec[i]) / (count + 1) for i in range(EMBEDDING_DIM)]
            vec = _l2_normalize(merged)
            samples_count = count + 1
        else:
            samples_count = 1
        speakers[clean_name] = {
            "name": clean_name,
            "role": role or (existing.get("role", "guest") if existing else "guest"),
            "preferred_language": preferred_language or (existing.get("preferred_language", "") if existing else ""),
            "notes": notes or (existing.get("notes", "") if existing else ""),
            "samples": samples_count,
            "embedding": [round(x, 6) for x in vec],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save()
        return {"ok": True, "name": clean_name, "samples": samples_count, "role": speakers[clean_name]["role"], "preferred_language": speakers[clean_name]["preferred_language"]}

    def recognize(self, wav_bytes: bytes) -> Dict[str, Any]:
        speakers = self._data.get("speakers") or {}
        if not speakers:
            return {"recognized": False, "name": "unknown", "confidence": 0.0, "reason": "no enrolled voices"}
        try:
            probe = extract_voiceprint(wav_bytes)
        except Exception as exc:
            return {"recognized": False, "name": "unknown", "confidence": 0.0, "reason": str(exc)}
        best_name, best_score, best_meta = "unknown", -1.0, None
        for name, meta in speakers.items():
            emb = meta.get("embedding")
            if not isinstance(emb, list) or len(emb) != EMBEDDING_DIM:
                continue
            score = cosine_similarity(probe, emb)
            if score > best_score:
                best_score, best_name, best_meta = score, name, meta
        if best_meta and best_score >= self.threshold:
            return {
                "recognized": True,
                "name": best_name,
                "role": best_meta.get("role", "guest"),
                "preferred_language": best_meta.get("preferred_language", ""),
                "confidence": round(best_score, 4),
            }
        return {"recognized": False, "name": "unknown", "confidence": round(max(0.0, best_score), 4)}

    def list_speakers(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": m.get("name", k),
                "role": m.get("role", "guest"),
                "preferred_language": m.get("preferred_language", ""),
                "samples": m.get("samples", 1),
                "notes": m.get("notes", ""),
            }
            for k, m in (self._data.get("speakers") or {}).items()
        ]

    def remove(self, name: str) -> bool:
        speakers = self._data.get("speakers") or {}
        if name in speakers:
            del speakers[name]
            self._save()
            return True
        return False


def main():
    parser = argparse.ArgumentParser(description="OpenPawPi local voiceprint enrollment CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_en = sub.add_parser("enroll", help="Record a voice sample from mic and enroll speaker")
    p_en.add_argument("--name", required=True, help="Speaker name (e.g. James, Andy)")
    p_en.add_argument("--role", default="family", help="Role (e.g. dad, mom, kid, grandparent)")
    p_en.add_argument("--lang", default="", help="Preferred language (zh or en)")
    p_en.add_argument("--notes", default="", help="Optional notes")
    p_en.add_argument("--workspace", default="workspace", help="Workspace directory")
    p_ls = sub.add_parser("list", help="List enrolled speakers")
    p_ls.add_argument("--workspace", default="workspace")
    p_rm = sub.add_parser("remove", help="Remove an enrolled speaker")
    p_rm.add_argument("--name", required=True)
    p_rm.add_argument("--workspace", default="workspace")
    args = parser.parse_args()

    reg = VoiceRegistry(Path(args.workspace) / "voices")
    if args.cmd == "list":
        print(json.dumps(reg.list_speakers(), ensure_ascii=False, indent=2))
        return
    if args.cmd == "remove":
        print(json.dumps({"removed": reg.remove(args.name)}, ensure_ascii=False))
        return
    from brain.mic_input import record_wav_push_to_talk
    print(f"🎙️ Enrolling voiceprint for '{args.name}'. Press Enter, speak naturally for 5–8 seconds, then press Enter to stop.")
    input("Press Enter when ready > ")
    wav = record_wav_push_to_talk(max_seconds=15.0)
    if not wav:
        print("❌ Recording too short, please try again.", file=sys.stderr)
        sys.exit(1)
    res = reg.enroll(args.name, wav, role=args.role, preferred_language=args.lang, notes=args.notes)
    print(f"✅ Enrolled voiceprint: {json.dumps(res, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
