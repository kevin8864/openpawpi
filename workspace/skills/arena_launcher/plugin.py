"""OpenPawPi Skill: Voice-triggered AR Arena + temporary on-demand Cloudflare Tunnel."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

_ARENA_PROC: Optional[subprocess.Popen] = None
_TUNNEL_PROC: Optional[subprocess.Popen] = None
_TUNNEL_URL: Optional[str] = None


def _find_arena_dir() -> Optional[Path]:
    env_dir = os.getenv("OPENPAWPI_ARENA_DIR")
    if env_dir and Path(env_dir).is_dir():
        return Path(env_dir)
    root = Path(__file__).resolve().parents[3]
    for cand in (root.parent / "OpenPawPi-AR-Arena", Path.home() / "openpawpi-ar-arena"):
        if (cand / "sim_harness" / "mujoco_arena_node.py").is_file():
            return cand
    return None


def puppy_start_arena(port: int = 8088, public_tunnel: bool = False) -> Dict[str, Any]:
    global _ARENA_PROC, _TUNNEL_PROC, _TUNNEL_URL
    arena_dir = _find_arena_dir()
    if arena_dir is None:
        return {"ok": False, "error": "OpenPawPi-AR-Arena directory not found"}

    if _ARENA_PROC is None or _ARENA_PROC.poll() is not None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(arena_dir)
        _ARENA_PROC = subprocess.Popen(
            [sys.executable, "-m", "sim_harness.mujoco_arena_node", "--port", str(port)],
            cwd=str(arena_dir),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(1.2)

    room_code = ""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=2.0) as r:
            room_code = json.loads(r.read().decode()).get("room_code", "")
    except Exception:
        pass

    public_url = None
    if public_tunnel and shutil.which("cloudflared"):
        if _TUNNEL_PROC is None or _TUNNEL_PROC.poll() is not None:
            _TUNNEL_URL = None
            _TUNNEL_PROC = subprocess.Popen(
                ["cloudflared", "tunnel", "--url", f"http://127.0.0.1:{port}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline and _TUNNEL_PROC.stdout:
                line = _TUNNEL_PROC.stdout.readline()
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                if m:
                    _TUNNEL_URL = m.group(0)
                    break
        public_url = f"{_TUNNEL_URL}/friend?room={room_code}" if _TUNNEL_URL else None
        if public_url:
            try:
                from autonomy.notifier import send_webhook_notification
                send_webhook_notification(
                    f"🎮 帕皮已开启 AR 恐龙对战！\n🔑 房间码：{room_code}\n🌐 好友联机链接：{public_url}"
                )
            except Exception:
                pass

    return {
        "ok": True,
        "port": port,
        "room_code": room_code,
        "local_url": f"http://127.0.0.1:{port}/",
        "friend_public_url": public_url,
    }


def puppy_stop_arena() -> Dict[str, Any]:
    global _ARENA_PROC, _TUNNEL_PROC, _TUNNEL_URL
    stopped = []
    for label, proc in (("arena", _ARENA_PROC), ("tunnel", _TUNNEL_PROC)):
        if proc is not None and proc.poll() is None:
            proc.terminate()
            stopped.append(label)
    _ARENA_PROC = None
    _TUNNEL_PROC = None
    _TUNNEL_URL = None
    return {"ok": True, "stopped": stopped}


TOOLS = [
    {
        "name": "puppy_start_arena",
        "description": "Start the OpenPawPi AR Arena battle game server (and optional temporary Cloudflare public tunnel for friends).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "public_tunnel": {"type": "boolean", "description": "Set true to open a temporary Cloudflare Tunnel URL for remote friends."},
                "port": {"type": "integer", "default": 8088},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "puppy_stop_arena",
        "description": "Stop the AR Arena battle server and close any temporary Cloudflare public tunnel.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def handle(name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    arguments = arguments or {}
    if name == "puppy_start_arena":
        return puppy_start_arena(port=int(arguments.get("port", 8088)), public_tunnel=bool(arguments.get("public_tunnel", False)))
    if name == "puppy_stop_arena":
        return puppy_stop_arena()
    return {"ok": False, "error": f"Unknown tool: {name}"}
