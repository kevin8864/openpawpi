"""Lightweight mobile-first Web Chat & /api/chat server for OpenPawPi (zero extra deps, shares VoiceBridge & LifeEngine)."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, urlparse

from .fast_path import match_fast_action, match_mode_switch
from .fast_tts import AUDIO_PLAY_LOCK
from .mode_manager import ModeManager


CHAT_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
<meta name="apple-mobile-web-app-title" content="OpenPawPi" />
<title>OpenPawPi Chat</title>
<style>
  :root {
    --bg: #0b1020; --panel: #131b31; --border: #233054;
    --user: #2563eb; --bot: #1b2644; --text: #f1f5ff; --muted: #8ea0c7; --accent: #38bdf8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; }
  body { display: flex; flex-direction: column; max-width: 720px; margin: 0 auto; }
  header {
    padding: 12px 14px; background: var(--panel); border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }
  .title { font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
  .meta { font-size: 12px; color: var(--muted); display: flex; align-items: center; gap: 8px; }
  .pill {
    padding: 3px 8px; border-radius: 999px; background: #1c2848; border: 1px solid #2e406e;
    font-size: 11px; color: #c7d6fa; cursor: pointer;
  }
  .pill.on { background: rgba(56,189,248,0.2); border-color: var(--accent); color: var(--accent); }
  .quick {
    display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; padding: 8px 10px;
    background: #0e1529; border-bottom: 1px solid var(--border);
  }
  .quick button {
    background: #192442; color: #dbe7ff; border: 1px solid #2a3b68;
    border-radius: 10px; padding: 7px 4px; font-size: 11px; cursor: pointer;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: center;
  }
  .quick button:active { transform: scale(0.96); background: #24355f; }
  .mode-bar { display: flex; gap: 6px; padding: 8px 10px; background: #0e1529; border-bottom: 1px solid var(--border); }
  .mode-bar button { flex: 1; border: 1px solid #2a3b68; border-radius: 9px; padding: 8px 3px; background: #192442; color: #dbe7ff; font-size: 11px; cursor: pointer; }
  .mode-bar button.active { border-color: var(--accent); background: rgba(56,189,248,0.2); color: #fff; }
  #coopLink { display: none; padding: 5px 10px; background: #0e1529; text-align: center; font-size: 12px; }
  main { flex: 1; overflow-y: auto; padding: 14px 12px; display: flex; flex-direction: column; gap: 10px; }
  .msg { max-width: 86%; padding: 10px 13px; border-radius: 16px; font-size: 14px; line-height: 1.5; word-break: break-word; }
  .msg.user { align-self: flex-end; background: var(--user); color: #fff; border-bottom-right-radius: 4px; }
  .msg.bot { align-self: flex-start; background: var(--bot); border: 1px solid #2a3b68; border-bottom-left-radius: 4px; }
  .msg .sub { display: block; margin-top: 4px; font-size: 11px; color: var(--muted); }
  .msg img { width: 100%; max-width: 340px; border-radius: 10px; margin-top: 6px; display: block; border: 1px solid #334678; }
  footer {
    padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); background: var(--panel);
    border-top: 1px solid var(--border); display: flex; gap: 8px;
  }
  input[type=text] {
    flex: 1; background: #0c1326; color: #fff; border: 1px solid #2c3d6b;
    border-radius: 999px; padding: 10px 15px; font-size: 15px; outline: none;
  }
  input[type=text]:focus { border-color: var(--accent); }
  .send {
    background: var(--accent); color: #051326; border: none; border-radius: 999px;
    padding: 0 18px; font-size: 14px; font-weight: 700; cursor: pointer;
  }
  .send:disabled { opacity: 0.5; }
</style>
</head>
<body>
  <header>
    <div class="title">🐕 OpenPawPi</div>
    <div class="meta">
      <span id="stBadge" class="pill">...</span>
      <button id="ttsToggle" class="pill"></button>
      <button id="langToggle" class="pill">中 / EN</button>
    </div>
  </header>
  <div class="mode-bar" id="modeBar">
    <button data-mode="companion" onclick="setMode('companion')">🧠 AI Companion<br>AI 陪伴</button>
    <button data-mode="ar_arena" onclick="setMode('ar_arena')">🎮 AR Arena<br>AR 机甲</button>
    <button data-mode="stock_remote" onclick="setMode('stock_remote')">🕹️ Stock Remote<br>原厂遥控</button>
  </div>
  <div id="coopLink">
    <a href="/ar" target="_blank">🎮 Driver 驾驶舱</a> ·
    <a href="/ar/friend" target="_blank">🤝 Wingman 僚机 2P</a> ·
    <a href="/coop" target="_blank">📺 Split (Demo / Debug)</a>
  </div>
  <div class="quick" id="quickBar"></div>
  <main id="chat"></main>
  <footer>
    <input id="inp" type="text" autocomplete="off" />
    <button id="sendBtn" class="send" onclick="sendInput()"></button>
  </footer>
<script>
const I18N = {
  en: {
    langBtn: '中文',
    ttsOff: '🔇 Silent', ttsOn: '🔊 Speak', ttsTitle: 'Toggle robot voice playback',
    connecting: 'Connecting...', offline: 'Offline', sim: 'Sim',
    welcome: 'Woof! Direct edge chat ready (zero long-connection / zero extra tokens). Type a message or tap a quick action above!',
    placeholder: 'Message PawPi, e.g. What do you see?', send: 'Send',
    thinking: 'Thinking...', fastTag: '⚡Fast-Path', brainTag: '🧠Brain', errTag: 'Error',
    noReply: '(no reply)', reqFail: 'Request failed: ',
    snapUser: '📷 Snap Photo', snapLookupUser: '📸 Look Up & Snap',
    snapBot: 'Current camera view:', snapLookupBot: 'Looked up & snapped:',
    wbUser: '🎨 Auto White Balance', wbDone: 'White balance recalibrated (Hardware AWB + Gray-World):',
    statusTpl: (st, pos, v) => `State: ${st}, Posture: ${pos}, Battery: ${v}`,
    quick: [
      { label: '📷 Photo', fn: () => takePhoto(false) },
      { label: '🎨 Auto WB', fn: () => calibrateWB() },
      { label: '🧍 Stand', text: 'Stand up' },
      { label: '🪑 Sit', text: 'Sit down' },
      { label: '😴 Nap', text: 'Go to sleep' },
      { label: '🐾 Walk', text: 'Walk forward' },
      { label: '🔄 Spin', text: 'Spin around' },
      { label: '👤 Who am I', text: 'Look at me, who am I?' },
      { label: '👀 See', text: 'What do you see?' },
      { label: '🔋 Status', fn: () => refreshStatus(true) },
    ],
  },
  zh: {
    langBtn: 'EN',
    ttsOff: '🔇 静音文字', ttsOn: '🔊 同步朗读', ttsTitle: '切换小狗是否出声朗读',
    connecting: '连接中...', offline: '离线', sim: '模拟',
    welcome: '汪！手机文字直连已就绪（零长连接 / 零额外 Token）。直接打字或点上方快捷按钮即可遥控我！',
    placeholder: '给帕皮发消息，比如：看看客厅有什么...', send: '发送',
    thinking: '思考中...', fastTag: '⚡极速直达', brainTag: '🧠大脑', errTag: '错误',
    noReply: '(无回复)', reqFail: '请求失败：',
    snapUser: '📷 拍一张', snapLookupUser: '📸 抬头拍一张',
    snapBot: '当前摄像头画面：', snapLookupBot: '抬头拍好啦：',
    wbUser: '🎨 自动白平衡调整', wbDone: '白平衡已自动校准（硬件 AWB + 灰世界补偿）：',
    statusTpl: (st, pos, v) => `当前状态：${st}，姿态：${pos}，电压：${v}`,
    quick: [
      { label: '📷 拍一张', fn: () => takePhoto(false) },
      { label: '🎨 自动白平衡', fn: () => calibrateWB() },
      { label: '🧍 站好', text: '站起来' },
      { label: '🪑 坐下', text: '坐下' },
      { label: '😴 趴下休息', text: '你休息吧' },
      { label: '🐾 往前走', text: '往前走' },
      { label: '🔄 转圈', text: '转圈' },
      { label: '👤 认认我', text: '看看我是谁' },
      { label: '👀 看到了啥', text: '你看到了什么？' },
      { label: '🔋 状态', fn: () => refreshStatus(true) },
    ],
  }
};

const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
const sendBtn = document.getElementById('sendBtn');
const stBadge = document.getElementById('stBadge');
const ttsToggle = document.getElementById('ttsToggle');
const langToggle = document.getElementById('langToggle');
const quickBar = document.getElementById('quickBar');
const modeBar = document.getElementById('modeBar');
const coopLink = document.getElementById('coopLink');
let lang = localStorage.getItem('openpawpi_chat_lang') || ((navigator.language || '').toLowerCase().startsWith('zh') ? 'zh' : 'en');
let speakAloud = true;
const T = () => I18N[lang] || I18N.en;

function applyLang() {
  const t = T();
  langToggle.textContent = t.langBtn;
  ttsToggle.textContent = speakAloud ? t.ttsOn : t.ttsOff;
  ttsToggle.classList.toggle('on', speakAloud);
  ttsToggle.title = t.ttsTitle;
  inp.placeholder = t.placeholder;
  sendBtn.textContent = t.send;
  quickBar.innerHTML = '';
  t.quick.forEach(item => {
    const b = document.createElement('button');
    b.textContent = item.label;
    b.onclick = item.fn ? item.fn : () => sendText(item.text);
    quickBar.appendChild(b);
  });
  const w = document.getElementById('welcomeMsg');
  if (w) w.textContent = t.welcome;
}

async function refreshMode() {
  try {
    const r = await fetch('/api/mode');
    if (!r.ok) return;
    const d = await r.json();
    modeBar.querySelectorAll('button').forEach(b => b.classList.toggle('active', b.dataset.mode === d.mode));
    coopLink.style.display = d.mode === 'ar_arena' ? 'block' : 'none';
  } catch (e) {}
}

async function setMode(mode) {
  try {
    await fetch('/api/mode', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({mode})});
    await refreshMode();
  } catch (e) {}
}

langToggle.onclick = () => {
  lang = (lang === 'zh') ? 'en' : 'zh';
  localStorage.setItem('openpawpi_chat_lang', lang);
  applyLang();
};

ttsToggle.onclick = () => {
  speakAloud = !speakAloud;
  ttsToggle.textContent = speakAloud ? T().ttsOn : T().ttsOff;
  ttsToggle.classList.toggle('on', speakAloud);
};

function addMsg(role, text, sub = '', imgUrl = '', id = '') {
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (id) div.id = id;
  div.textContent = text;
  if (imgUrl) {
    const img = document.createElement('img');
    img.src = imgUrl;
    div.appendChild(img);
  }
  if (sub) {
    const s = document.createElement('span');
    s.className = 'sub';
    s.textContent = sub;
    div.appendChild(s);
  }
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

async function refreshStatus(showBubble = false) {
  try {
    const r = await fetch('/api/status');
    const d = await r.json();
    const v = d.battery_v ? `${Number(d.battery_v).toFixed(2)}V` : T().sim;
    stBadge.textContent = `${d.life_state || 'OK'} · ${v}`;
    if (showBubble) addMsg('bot', T().statusTpl(d.life_state || 'OK', d.posture || 'stand', v));
  } catch (e) {
    stBadge.textContent = T().offline;
  }
}

async function takePhoto(lookup = false) {
  addMsg('user', lookup ? T().snapLookupUser : T().snapUser);
  const url = `/api/snapshot?lookup=${lookup ? 1 : 0}&t=${Date.now()}`;
  addMsg('bot', lookup ? T().snapLookupBot : T().snapBot, '', url);
}

async function calibrateWB() {
  addMsg('user', T().wbUser);
  const pending = addMsg('bot', T().thinking);
  try {
    const r = await fetch('/api/camera/wb', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    const d = await r.json();
    pending.remove();
    if (d.ok) {
      const imgUrl = d.can_snapshot ? `/api/snapshot?lookup=0&t=${Date.now()}` : '';
      const detail = d.hw_recalibrated ? `v4l2 (${d.device || '/dev/video0'}) + Gray-World AWB` : 'Gray-World AWB';
      addMsg('bot', T().wbDone, detail, imgUrl);
    } else {
      addMsg('bot', d.error || T().errTag, T().errTag);
    }
  } catch (e) {
    pending.textContent = T().reqFail + e;
  }
}

async function sendText(text) {
  const msg = (text || '').trim();
  if (!msg) return;
  addMsg('user', msg);
  sendBtn.disabled = true;
  const thinking = addMsg('bot', T().thinking);
  try {
    let d = null;
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const r = await fetch('/api/chat', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({text: msg, speak: speakAloud})
        });
        const raw = await r.text();
        d = JSON.parse(raw);
        break;
      } catch (err) {
        if (attempt === 0) {
          await new Promise(res => setTimeout(res, 1800));
          continue;
        }
        throw err;
      }
    }
    thinking.remove();
    const sub = d.ok ? `${d.fast_path ? T().fastTag : T().brainTag} · ${d.latency_ms}ms` : T().errTag;
    addMsg('bot', d.reply || d.error || T().noReply, sub, d.image_url || '');
    refreshStatus(false);
  } catch (e) {
    thinking.textContent = lang === 'en' ? 'Connection hiccup — please tap again!' : '网络波动了一下，再点一次就好！';
  } finally {
    sendBtn.disabled = false;
  }
}

function sendInput() {
  const v = inp.value;
  inp.value = '';
  sendText(v);
}
inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') sendInput(); });
addMsg('bot', T().welcome, '', '', 'welcomeMsg');
applyLang();
refreshStatus(false);
refreshMode();
setInterval(() => refreshStatus(false), 15000);
setInterval(refreshMode, 3000);
</script>
</body>
</html>
"""


def _unwrap_mcp_result(res: Any) -> Any:
    """Unwrap standard MCP {'content': [{'type': 'text', 'text': '<json>'}]} envelope into a Python dict."""
    if isinstance(res, dict) and isinstance(res.get("content"), list) and res["content"]:
        first = res["content"][0]
        if isinstance(first, dict) and isinstance(first.get("text"), str):
            try:
                return json.loads(first["text"])
            except Exception:
                return first["text"]
    return res


def _compute_gray_world_gains(data: bytes) -> Optional[tuple[float, float, float]]:
    """Estimate conservative (r, g, b) Gray-World white-balance gains from a single calibration JPEG."""
    if not data or data[:2] != b"\xff\xd8":
        return None
    try:
        import io
        import numpy as np
        from PIL import Image

        img = Image.open(io.BytesIO(data)).convert("RGB")
        arr = np.asarray(img, dtype=np.float32)
        means = arr.mean(axis=(0, 1))
        if np.any(means < 5.0):
            return None
        gray = float(means.mean())
        gains = np.clip(gray / means, 0.75, 1.35)
        return (round(float(gains[0]), 3), round(float(gains[1]), 3), round(float(gains[2]), 3))
    except Exception:
        return None


def _apply_wb_gains(data: bytes, gains: Optional[tuple[float, float, float]]) -> bytes:
    """Apply locked (r, g, b) white-balance gains to JPEG bytes without re-guessing per frame."""
    if not gains or not data or data[:2] != b"\xff\xd8":
        return data
    try:
        import io
        import numpy as np
        from PIL import Image

        img = Image.open(io.BytesIO(data)).convert("RGB")
        arr = np.asarray(img, dtype=np.float32)
        g = np.array(gains, dtype=np.float32)
        balanced = np.clip(arr * g, 0, 255).astype(np.uint8)
        out = io.BytesIO()
        Image.fromarray(balanced, mode="RGB").save(out, format="JPEG", quality=88)
        return out.getvalue()
    except Exception:
        return data


def _recalibrate_v4l2_wb() -> dict:
    """Re-trigger USB camera hardware Auto White Balance on Linux/Pi 5 via v4l2-ctl."""
    import shutil
    import subprocess
    import sys

    if not sys.platform.startswith("linux") or not shutil.which("v4l2-ctl"):
        return {"hw_recalibrated": False, "device": ""}
    for dev in ("/dev/video0", "/dev/video1"):
        if not os.path.exists(dev):
            continue
        for ctrl in ("white_balance_automatic", "white_balance_temperature_auto"):
            r0 = subprocess.run(["v4l2-ctl", "-d", dev, "-c", f"{ctrl}=0"], capture_output=True, timeout=2)
            if r0.returncode == 0:
                time.sleep(0.15)
                subprocess.run(["v4l2-ctl", "-d", dev, "-c", f"{ctrl}=1"], capture_output=True, timeout=2)
                subprocess.run(["v4l2-ctl", "-d", dev, "-c", "auto_exposure=3"], capture_output=True, timeout=2)
                return {"hw_recalibrated": True, "device": dev, "control": ctrl}
    return {"hw_recalibrated": False, "device": ""}


def create_web_chat_server(
    host: str = "0.0.0.0",
    port: int = 8090,
    mcp: Any = None,
    bridge: Any = None,
    life: Any = None,
    turn_lock: Optional[threading.Lock] = None,
    speaker: Optional[Callable[[str], Any]] = None,
    snapshot_fn: Optional[Callable[[bool], bytes]] = None,
    mode_manager: Optional[ModeManager] = None,
    eyes_fn: Optional[Callable[[str], Any]] = None,
    sfx_fn: Optional[Callable[[str], Any]] = None,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer exposing mobile PWA chat + /api/chat + /api/snapshot + /api/status."""
    lock = turn_lock or threading.Lock()
    awb_state: dict[str, Any] = {"enabled": False, "gains": None}

    def _default_snapshot(lookup: bool = False) -> bytes:
        if lookup and mcp is not None:
            try:
                mcp.call("puppy_set_pose", {"pitch": 0.36, "height": -9.5, "x_shift": -0.2, "run_time": 450})
                time.sleep(0.55)
            except Exception:
                pass
        try:
            # Prefer Hiwonder web_video_server snapshot on Pi 5 (avoids /dev/video0 lock)
            with urllib.request.urlopen("http://127.0.0.1:8080/snapshot?topic=/usb_cam/image_raw", timeout=2.0) as resp:
                data = resp.read()
                if data:
                    return data
        except Exception:
            pass
        from vision.camera import CameraCapture
        return CameraCapture("auto").capture_frame()

    snap_provider = snapshot_fn or _default_snapshot

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                body = CHAT_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path in ("/ar", "/ar/friend", "/coop"):
                self.send_response(302)
                req_host = (self.headers.get("Host") or "127.0.0.1").split(":")[0]
                dest = {"/ar": "/", "/ar/friend": "/friend", "/coop": "/coop"}[parsed.path]
                self.send_header("Location", f"http://{req_host}:8088{dest}")
                self.end_headers()
                return

            if parsed.path == "/api/status":
                st = {}
                if mcp is not None:
                    try:
                        raw = mcp.call("puppy_get_status", {})
                        if isinstance(raw, dict):
                            st = raw
                    except Exception:
                        pass
                self._send_json(200, {
                    "ok": True,
                    "life_state": getattr(life, "state", "UNKNOWN") if life else "OFF",
                    "battery_v": st.get("battery_v", 0.0),
                    "posture": st.get("posture", "stand"),
                })
                return

            if parsed.path == "/api/camera/wb":
                hw = _recalibrate_v4l2_wb()
                can_snap = mode_manager is None or mode_manager.is_camera_allowed()
                gains = None
                if can_snap:
                    try:
                        cal_jpg = snap_provider(False)
                        gains = _compute_gray_world_gains(cal_jpg)
                    except Exception:
                        gains = None
                awb_state["enabled"] = bool(data.get("enabled", True))
                awb_state["gains"] = gains if awb_state["enabled"] else None
                self._send_json(200, {
                    "ok": True,
                    "awb_enabled": awb_state["enabled"],
                    "gains": list(gains) if gains else None,
                    "hw_recalibrated": hw.get("hw_recalibrated", False),
                    "device": hw.get("device", ""),
                    "can_snapshot": can_snap,
                })
                return

            if parsed.path == "/api/mode":
                self._send_json(200, mode_manager.get_status() if mode_manager else {"mode": "companion", "transitioning": False, "ar_running": False, "leases": {}})
                return

            if parsed.path == "/api/snapshot":
                if mode_manager is not None and not mode_manager.is_camera_allowed():
                    self._send_json(409, {"ok": False, "error": "camera is leased to the current mode", "mode": mode_manager.mode})
                    return
                qs = parse_qs(parsed.query)
                lookup = qs.get("lookup", ["0"])[0] in ("1", "true", "yes")
                if life:
                    life.set_busy(True)
                try:
                    data = snap_provider(lookup)
                    if awb_state["enabled"] and awb_state["gains"]:
                        data = _apply_wb_gains(data, awb_state["gains"])
                finally:
                    if life and (mode_manager is None or mode_manager.is_voice_motion_allowed()):
                        life.set_busy(False)
                is_jpg = data[:2] == b"\xff\xd8"
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg" if is_jpg else "application/octet-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            self._send_json(404, {"ok": False, "error": "not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path not in ("/api/chat", "/api/mode", "/api/hw/eyes", "/api/hw/sfx", "/api/camera/wb"):
                self._send_json(404, {"ok": False, "error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(max(0, min(length, 65536)))
                data = json.loads(raw.decode("utf-8") or "{}")
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": f"invalid json: {exc}"})
                return

            if parsed.path == "/api/camera/wb":
                hw = _recalibrate_v4l2_wb()
                can_snap = mode_manager is None or mode_manager.is_camera_allowed()
                gains = None
                if can_snap:
                    try:
                        cal_jpg = snap_provider(False)
                        gains = _compute_gray_world_gains(cal_jpg)
                    except Exception:
                        gains = None
                awb_state["enabled"] = bool(data.get("enabled", True))
                awb_state["gains"] = gains if awb_state["enabled"] else None
                self._send_json(200, {
                    "ok": True,
                    "awb_enabled": awb_state["enabled"],
                    "gains": list(gains) if gains else None,
                    "hw_recalibrated": hw.get("hw_recalibrated", False),
                    "device": hw.get("device", ""),
                    "can_snapshot": can_snap,
                })
                return

            if parsed.path == "/api/mode":
                if mode_manager is None:
                    self._send_json(404, {"ok": False, "error": "mode manager unavailable"})
                    return
                try:
                    self._send_json(200, mode_manager.switch_mode(str(data.get("mode", ""))))
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                except Exception as exc:
                    self._send_json(500, {"ok": False, "error": str(exc)})
                return

            if parsed.path == "/api/hw/eyes":
                if mode_manager is None or mode_manager.mode != "ar_arena" or eyes_fn is None:
                    self._send_json(409, {"ok": False, "error": "eyes hardware is not leased to AR Arena"})
                    return
                pattern = str(data.get("pattern", "")).strip()
                if not pattern:
                    self._send_json(400, {"ok": False, "error": "pattern required"})
                    return
                eyes_fn(pattern)
                self._send_json(200, {"ok": True, "pattern": pattern})
                return

            if parsed.path == "/api/hw/sfx":
                if mode_manager is None or mode_manager.mode != "ar_arena" or sfx_fn is None:
                    self._send_json(409, {"ok": False, "error": "speaker hardware is not leased to AR Arena"})
                    return
                value = str(data.get("text") or data.get("sfx") or "").strip()
                if not value:
                    self._send_json(400, {"ok": False, "error": "sfx required"})
                    return
                def _play() -> None:
                    if not AUDIO_PLAY_LOCK.acquire(blocking=False):
                        return
                    try:
                        sfx_fn(value)
                    finally:
                        AUDIO_PLAY_LOCK.release()
                threading.Thread(target=_play, daemon=True, name="openpawpi-ar-sfx").start()
                self._send_json(200, {"ok": True, "sfx": value, "queued": True})
                return

            text = str(data.get("text", "")).strip()
            want_speak = bool(data.get("speak", False))
            if not text:
                self._send_json(400, {"ok": False, "error": "empty text"})
                return

            t0 = time.monotonic()
            with lock:
                if life:
                    if mode_manager is None or mode_manager.is_voice_motion_allowed():
                        life.notify_interaction("thinking")
                    life.set_busy(True)
                try:
                    # Handle sleep commands cleanly (only in Companion mode; never disrupt AR/Remote!)
                    from .wake_daemon import matches_sleep_word
                    if matches_sleep_word(text):
                        if mode_manager is not None and not mode_manager.is_voice_motion_allowed():
                            self._send_json(409, {"ok": False, "error": "sleep is disabled outside companion mode", "mode": mode_manager.mode})
                            return
                        if life:
                            life.enter_sleepy(play_yawn=want_speak)
                        en_mode = os.getenv("OPENPAWPI_LANG", "").strip().lower().startswith("en")
                        reply = "Okay, taking a quick nap! Message me anytime!" if en_mode else "好的，我先趴着休息啦，有事随时发消息叫我！"
                        if want_speak and speaker:
                            speaker(reply)
                        self._send_json(200, {"ok": True, "reply": reply, "fast_path": True, "latency_ms": int((time.monotonic() - t0) * 1000)})
                        return

                    # 1. Try <1ms Fast-Path first
                    requested_mode = match_mode_switch(text)
                    if requested_mode and mode_manager is not None:
                        result = mode_manager.switch_mode(requested_mode)
                        reply = f"Mode switched to {requested_mode}."
                        self._send_json(200, {"ok": True, "reply": reply, "mode": result.get("mode"), "fast_path": True, "latency_ms": int((time.monotonic() - t0) * 1000)})
                        return
                    fast = match_fast_action(text)
                    if fast is not None and mode_manager is not None and not mode_manager.is_voice_motion_allowed() and fast.tool in ("puppy_move", "puppy_run_action", "puppy_set_pose"):
                        self._send_json(409, {"ok": False, "error": "motion fast-path is disabled in the current mode", "mode": mode_manager.mode})
                        return
                    if fast is not None and mode_manager is not None and not mode_manager.is_camera_allowed() and fast.tool in ("puppy_see", "puppy_recognize_person"):
                        owner = "AR Arena" if mode_manager.mode == "ar_arena" else "Stock Remote App"
                        self._send_json(409, {"ok": False, "error": f"camera is currently leased to {owner} — switch back to AI Companion first", "mode": mode_manager.mode})
                        return
                    if fast is not None and mcp is not None:
                        res = _unwrap_mcp_result(mcp.call(fast.tool, fast.arguments))
                        img_url = ""
                        if fast.tool == "puppy_recognize_person":
                            from .wake_daemon import load_person_greeting
                            en_mode = os.getenv("OPENPAWPI_LANG", "").strip().lower().startswith("en")
                            if isinstance(res, dict) and res.get("matched") and res.get("name"):
                                name = res["name"]
                                if life:
                                    life.set_eyes("happy_green")
                                ws = Path(__file__).resolve().parents[1] / "workspace"
                                custom = load_person_greeting(ws, name)
                                reply = custom.get("reply") or (f"Woof! You are {name}! Good to see you!" if en_mode else f"汪！你是{name}呀，好开心见到你！")
                                custom_action = custom.get("action", "")
                                if custom_action and (mode_manager is None or mode_manager.is_voice_motion_allowed()):
                                    mcp.call("puppy_run_action", {"action_name": custom_action})
                            else:
                                ws = Path(__file__).resolve().parents[1] / "workspace"
                                stranger = load_person_greeting(ws, "_stranger")
                                if stranger:
                                    if life:
                                        life.set_eyes("curious_yellow")
                                    reply = stranger.get("reply") or "汪！"
                                    custom_action = stranger.get("action", "")
                                    if custom_action and (mode_manager is None or mode_manager.is_voice_motion_allowed()):
                                        mcp.call("puppy_run_action", {"action_name": custom_action})
                                else:
                                    reply = "Hmm, lean a little closer so I can see your face!" if en_mode else "嗯，再靠近一点让我看清你的脸吧！"
                        elif fast.tool == "puppy_see":
                            en_mode = os.getenv("OPENPAWPI_LANG", "").strip().lower().startswith("en")
                            if isinstance(res, dict):
                                desc = str(res.get("description") or res.get("error") or "").strip()
                            else:
                                desc = str(res or "").strip()
                            reply = desc or ("I'm looking around!" if en_mode else "我正在四处张望呢！")
                            img_url = f"/api/snapshot?t={int(time.time() * 1000)}"
                        else:
                            reply = fast.reply
                        if want_speak and speaker and reply:
                            speaker(reply)
                        payload = {"ok": True, "reply": reply, "fast_path": True, "latency_ms": int((time.monotonic() - t0) * 1000)}
                        if img_url:
                            payload["image_url"] = img_url
                        self._send_json(200, payload)
                        return

                    # 2. Full LLM + MCP tools turn via shared VoiceBridge (respecting silent/speak toggle)
                    if bridge is None:
                        self._send_json(503, {"ok": False, "error": "bridge unavailable"})
                        return
                    orig_speaker = bridge.speaker
                    captured: list[str] = []
                    bridge.speaker = (lambda m: (captured.append(m), speaker(m) if (want_speak and speaker) else None))
                    try:
                        tools = mcp.tools() if mcp is not None else None
                        if tools and mode_manager is not None:
                            blocked = set()
                            if not mode_manager.is_voice_motion_allowed():
                                blocked.update({"puppy_move", "puppy_run_action", "puppy_set_pose"})
                            if not mode_manager.is_camera_allowed():
                                blocked.update({"puppy_see", "puppy_recognize_person"})
                            if blocked:
                                tools = [t for t in tools if t.get("name") not in blocked]
                        en_mode = os.getenv("OPENPAWPI_LANG", "").strip().lower().startswith("en")
                        turn_text = f"[Reply strictly in 1 short cheerful English sentence] {text}" if en_mode else text
                        res = bridge.run_turn(turn_text, tools=tools)
                        reply = (captured[-1] if captured else (getattr(res, "content", "") or "")).strip() or "收到！"
                    finally:
                        bridge.speaker = orig_speaker
                    self._send_json(200, {"ok": True, "reply": reply, "fast_path": False, "latency_ms": int((time.monotonic() - t0) * 1000)})
                except Exception as exc:
                    self._send_json(500, {"ok": False, "error": str(exc)})
                finally:
                    if life and (mode_manager is None or mode_manager.is_voice_motion_allowed()):
                        life.set_busy(False)
                        life.notify_interaction("ready")

    return ThreadingHTTPServer((host, port), Handler)


def start_web_chat_server(
    host: str = "0.0.0.0",
    port: int = 8090,
    **kwargs: Any,
) -> ThreadingHTTPServer:
    srv = create_web_chat_server(host=host, port=port, **kwargs)
    threading.Thread(target=srv.serve_forever, daemon=True, name="openpawpi-web-chat").start()
    return srv
