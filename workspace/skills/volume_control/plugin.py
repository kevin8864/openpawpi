"""OpenPawPi Skill: Cross-platform Speaker Volume Control (Pi 5 PulseAudio/ALSA + macOS)."""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
from typing import Any, Dict, Optional


def _run(cmd: list[str], timeout: float = 4.0) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def _clamp(pct: int) -> int:
    return max(0, min(100, int(pct)))


def _get_volume_pct() -> Optional[int]:
    sys_name = platform.system()
    if sys_name == "Darwin":
        res = _run(["osascript", "-e", "output volume of (get volume settings)"])
        if res.returncode == 0 and res.stdout.strip().isdigit():
            return _clamp(int(res.stdout.strip()))
        return None
    if shutil.which("pactl"):
        res = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
        if res.returncode == 0:
            m = re.search(r"(\d+)%", res.stdout)
            if m:
                return _clamp(int(m.group(1)))
    if shutil.which("amixer"):
        for ctl in ("Speaker", "PCM", "Master"):
            res = _run(["amixer", "sget", ctl])
            if res.returncode == 0:
                m = re.search(r"\[(\d+)%\]", res.stdout)
                if m:
                    return _clamp(int(m.group(1)))
    return None


def _set_volume_pct(percent: int) -> tuple[bool, str]:
    pct = _clamp(percent)
    sys_name = platform.system()
    if sys_name == "Darwin":
        res = _run(["osascript", "-e", f"set volume output volume {pct}"])
        return (res.returncode == 0, res.stderr.strip() or "ok")
    if shutil.which("pactl"):
        res = _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"])
        if res.returncode == 0:
            return (True, "pactl")
    if shutil.which("amixer"):
        for ctl in ("Speaker", "PCM", "Master"):
            res = _run(["amixer", "sset", ctl, f"{pct}%"])
            if res.returncode == 0:
                return (True, f"amixer:{ctl}")
    return (False, "No supported audio mixer (pactl/amixer/osascript) found")


def puppy_get_volume() -> Dict[str, Any]:
    pct = _get_volume_pct()
    if pct is None:
        return {"ok": False, "error": "Unable to read current speaker volume"}
    return {"ok": True, "volume_percent": pct}


def puppy_set_volume(percent: int) -> Dict[str, Any]:
    pct = _clamp(percent)
    ok, backend = _set_volume_pct(pct)
    if not ok:
        return {"ok": False, "error": backend}
    return {"ok": True, "volume_percent": pct, "backend": backend}


def puppy_adjust_volume(delta: int) -> Dict[str, Any]:
    cur = _get_volume_pct()
    if cur is None:
        cur = 40
    target = _clamp(cur + int(delta))
    ok, backend = _set_volume_pct(target)
    if not ok:
        return {"ok": False, "error": backend}
    return {"ok": True, "previous_percent": cur, "volume_percent": target, "delta": int(delta), "backend": backend}


TOOLS = [
    {
        "name": "vol_get",
        "description": "Get PawPi's current speaker volume percentage (0-100).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "vol_set",
        "description": "Set PawPi's speaker volume to an exact percentage (0-100).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "percent": {"type": "integer", "minimum": 0, "maximum": 100, "description": "Target volume percent (0-100)."}
            },
            "required": ["percent"],
            "additionalProperties": False,
        },
    },
    {
        "name": "vol_adjust",
        "description": "Raise or lower PawPi's speaker volume by a relative delta (e.g. +15 louder, -15 quieter).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "delta": {"type": "integer", "minimum": -100, "maximum": 100, "description": "Relative volume change (+ louder, - quieter)."}
            },
            "required": ["delta"],
            "additionalProperties": False,
        },
    },
]


def handle(name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    arguments = arguments or {}
    if name in ("vol_get", "puppy_get_volume"):
        return puppy_get_volume()
    if name in ("vol_set", "puppy_set_volume"):
        return puppy_set_volume(percent=int(arguments.get("percent", 40)))
    if name in ("vol_adjust", "puppy_adjust_volume"):
        return puppy_adjust_volume(delta=int(arguments.get("delta", 0)))
    return {"ok": False, "error": f"Unknown tool: {name}"}
