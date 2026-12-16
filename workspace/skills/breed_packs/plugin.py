"""OpenPawPi Skill: Voice-Switchable Sim-to-Real Breed Personality & Gait Packs (Corgi / Cat / Husky)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

STATE_FILE = Path(__file__).resolve().parents[2] / "active_breed.json"

BREED_PACKS: Dict[str, Dict[str, Any]] = {
    "default": {
        "name_zh": "帕皮原版小狗",
        "name_en": "Default PawPi",
        "rl_policy": "rl_stable_trot",
        "pose": {"height": -9.8, "x_shift": 0.6, "roll": 0.0, "pitch": 0.0},
        "gait": {"overlap_time": 0.40, "swing_time": 0.30, "clearance_time": 0.26, "z_clearance": 3.0},
        "eye_pattern": "breathe_blue",
        "sfx": "bark_happy",
        "description": "Balanced 3-leg-grounded desktop puppy stance & gait.",
    },
    "corgi": {
        "name_zh": "短腿小柯基",
        "name_en": "Short-Leg Corgi",
        "rl_policy": "rl_corgi_trot",
        "pose": {"height": -7.4, "x_shift": 0.6, "roll": 0.04, "pitch": 0.04},
        "gait": {"overlap_time": 0.30, "swing_time": 0.22, "clearance_time": 0.18, "z_clearance": 2.2},
        "eye_pattern": "happy_green",
        "sfx": "bark_happy",
        "description": "Low short-leg stance, brisk rapid trot, playful hip wiggle.",
    },
    "cat": {
        "name_zh": "优雅小猫咪",
        "name_en": "Stealthy Cat",
        "rl_policy": "rl_cat_prowl",
        "pose": {"height": -9.2, "x_shift": 0.5, "roll": 0.0, "pitch": 0.02},
        "gait": {"overlap_time": 0.45, "swing_time": 0.34, "clearance_time": 0.30, "z_clearance": 2.4},
        "eye_pattern": "thinking_amber",
        "sfx": "purr_happy",
        "description": "Ultra-smooth zero-bobbing feline glide, calm & loves napping.",
    },
    "husky": {
        "name_zh": "活泼哈士奇",
        "name_en": "Energetic Husky",
        "rl_policy": "rl_husky_bound",
        "pose": {"height": -10.2, "x_shift": 0.6, "roll": 0.0, "pitch": 0.06},
        "gait": {"overlap_time": 0.34, "swing_time": 0.26, "clearance_time": 0.20, "z_clearance": 3.3},
        "eye_pattern": "blink_cyan",
        "sfx": "bark_happy",
        "description": "Tall energetic high-step stride tuned for CG stability with top mic + sonar.",
    },
}

_ALIASES = {
    "柯基": "corgi", "小柯基": "corgi", "corgi": "corgi",
    "猫": "cat", "猫咪": "cat", "猫步": "cat", "cat": "cat",
    "哈士奇": "husky", "二哈": "husky", "husky": "husky",
    "默认": "default", "帕皮": "default", "原版": "default", "default": "default",
}


def _resolve_breed(raw: str) -> str:
    low = (raw or "default").strip().lower()
    if low in BREED_PACKS:
        return low
    for k, v in _ALIASES.items():
        if k in low:
            return v
    return "default"


def puppy_list_breeds() -> Dict[str, Any]:
    active = "default"
    if STATE_FILE.is_file():
        try:
            active = json.loads(STATE_FILE.read_text(encoding="utf-8")).get("breed", "default")
        except Exception:
            pass
    return {
        "ok": True,
        "active_breed": active,
        "breeds": {k: {"name_zh": v["name_zh"], "name_en": v["name_en"], "rl_policy": v["rl_policy"]} for k, v in BREED_PACKS.items()},
    }


def puppy_set_breed(breed: str = "corgi") -> Dict[str, Any]:
    key = _resolve_breed(breed)
    pack = BREED_PACKS[key]
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({"breed": key, **pack}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Best-effort live push to real PuppyPi rosbridge if online
    applied_hw = False
    try:
        from mcp_server.backends.rosbridge_backend import RosbridgeRobotBackend
        rb = RosbridgeRobotBackend()
        rb.set_pose(**pack["pose"], yaw=0.0, run_time=450)
        rb._publish("/puppy_control/gait", "puppy_control/Gait", pack["gait"])
        applied_hw = True
    except Exception:
        pass

    return {
        "ok": True,
        "breed": key,
        "name_zh": pack["name_zh"],
        "rl_policy": pack["rl_policy"],
        "eye_pattern": pack["eye_pattern"],
        "applied_hw": applied_hw,
    }


TOOLS = [
    {
        "name": "breed_set_pack",
        "description": "Switch PuppyPi's walking gait, height, eye color, and personality pack (corgi, cat, husky, or default).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "breed": {"type": "string", "enum": ["corgi", "cat", "husky", "default"], "description": "Target breed style."},
            },
            "required": ["breed"],
            "additionalProperties": False,
        },
    },
    {
        "name": "breed_list_packs",
        "description": "List available breed walking & personality packs.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def handle(name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    arguments = arguments or {}
    if name in ("breed_set_pack", "puppy_set_breed"):
        return puppy_set_breed(breed=str(arguments.get("breed", "default")))
    if name in ("breed_list_packs", "puppy_list_breeds"):
        return puppy_list_breeds()
    return {"ok": False, "error": f"Unknown tool: {name}"}
