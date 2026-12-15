"""Lightweight mobile-first Web Chat & /api/chat server for OpenPawPi (zero extra deps, shares VoiceBridge & LifeEngine)."""
from __future__ import annotations

import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, urlparse

from .fast_path import match_fast_action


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
    display: flex; gap: 6px; padding: 8px 12px; overflow-x: auto; background: #0e1529;
    border-bottom: 1px solid var(--border); -webkit-overflow-scrolling: touch;
  }
  .quick button {
    flex: 0 0 auto; background: #192442; color: #dbe7ff; border: 1px solid #2a3b68;
    border-radius: 999px; padding: 6px 11px; font-size: 12px; cursor: pointer;
  }
  .quick button:active { transform: scale(0.96); background: #24355f; }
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
      <span id="stBadge" class="pill">连接中...</span>
      <button id="ttsToggle" class="pill" title="切换小狗是否出声朗读">🔇 静音文字</button>
    </div>
  </header>
  <div class="quick">
    <button onclick="takePhoto(false)">📷 拍一张</button>
    <button onclick="takePhoto(true)">📸 抬头拍</button>
    <button onclick="sendText('站起来')">🧍 站好</button>
    <button onclick="sendText('坐下')">🪑 坐下</button>
    <button onclick="sendText('你休息吧')">😴 趴下休息</button>
    <button onclick="sendText('往前走')">🐾 往前走</button>
    <button onclick="sendText('看看我是谁')">👤 认认我</button>
    <button onclick="refreshStatus(true)">🔋 状态</button>
  </div>
  <main id="chat">
    <div class="msg bot">汪！手机文字直连已就绪（零长连接 / 零额外 Token）。直接打字或点上方快捷按钮即可遥控我！</div>
  </main>
  <footer>
    <input id="inp" type="text" placeholder="给帕皮发消息，比如：看看客厅有什么..." autocomplete="off" />
    <button id="sendBtn" class="send" onclick="sendInput()">发送</button>
  </footer>
<script>
const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
const sendBtn = document.getElementById('sendBtn');
const stBadge = document.getElementById('stBadge');
const ttsToggle = document.getElementById('ttsToggle');
let speakAloud = false;

ttsToggle.onclick = () => {
  speakAloud = !speakAloud;
  ttsToggle.textContent = speakAloud ? '🔊 同步朗读' : '🔇 静音文字';
  ttsToggle.classList.toggle('on', speakAloud);
};

function addMsg(role, text, sub = '', imgUrl = '') {
  const div = document.createElement('div');
  div.className = 'msg ' + role;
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
    const v = d.battery_v ? `${Number(d.battery_v).toFixed(2)}V` : '模拟';
    stBadge.textContent = `${d.life_state || 'OK'} · ${v}`;
    if (showBubble) addMsg('bot', `当前状态：${d.life_state || 'OK'}，姿态：${d.posture || 'stand'}，电压：${v}`);
  } catch (e) {
    stBadge.textContent = '离线';
  }
}

async function takePhoto(lookup = false) {
  addMsg('user', lookup ? '📸 抬头拍一张' : '📷 拍一张');
  const url = `/api/snapshot?lookup=${lookup ? 1 : 0}&t=${Date.now()}`;
  addMsg('bot', lookup ? '抬头拍好啦：' : '当前摄像头画面：', '', url);
}

async function sendText(text) {
  const msg = (text || '').trim();
  if (!msg) return;
  addMsg('user', msg);
  sendBtn.disabled = true;
  const thinking = addMsg('bot', '思考中...');
  try {
    const r = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text: msg, speak: speakAloud})
    });
    const d = await r.json();
    thinking.remove();
    const sub = d.ok ? `${d.fast_path ? '⚡极速直达' : '🧠大脑'} · ${d.latency_ms}ms` : '错误';
    addMsg('bot', d.reply || d.error || '(无回复)', sub);
    refreshStatus(false);
  } catch (e) {
    thinking.textContent = '请求失败：' + e;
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
refreshStatus(false);
setInterval(() => refreshStatus(false), 15000);
</script>
</body>
</html>
"""


def create_web_chat_server(
    host: str = "0.0.0.0",
    port: int = 8090,
    mcp: Any = None,
    bridge: Any = None,
    life: Any = None,
    turn_lock: Optional[threading.Lock] = None,
    speaker: Optional[Callable[[str], Any]] = None,
    snapshot_fn: Optional[Callable[[bool], bytes]] = None,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer exposing mobile PWA chat + /api/chat + /api/snapshot + /api/status."""
    lock = turn_lock or threading.Lock()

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

            if parsed.path == "/api/snapshot":
                qs = parse_qs(parsed.query)
                lookup = qs.get("lookup", ["0"])[0] in ("1", "true", "yes")
                if life:
                    life.set_busy(True)
                try:
                    data = snap_provider(lookup)
                finally:
                    if life:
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
            if parsed.path != "/api/chat":
                self._send_json(404, {"ok": False, "error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(max(0, min(length, 65536)))
                data = json.loads(raw.decode("utf-8") or "{}")
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": f"invalid json: {exc}"})
                return

            text = str(data.get("text", "")).strip()
            want_speak = bool(data.get("speak", False))
            if not text:
                self._send_json(400, {"ok": False, "error": "empty text"})
                return

            t0 = time.monotonic()
            with lock:
                if life:
                    life.notify_interaction("thinking")
                    life.set_busy(True)
                try:
                    # Handle sleep commands cleanly
                    from .wake_daemon import matches_sleep_word
                    if matches_sleep_word(text):
                        if life:
                            life.enter_sleepy(play_yawn=want_speak)
                        reply = "好的，我先趴着休息啦，有事随时发消息叫我！"
                        if want_speak and speaker:
                            speaker(reply)
                        self._send_json(200, {"ok": True, "reply": reply, "fast_path": True, "latency_ms": int((time.monotonic() - t0) * 1000)})
                        return

                    # 1. Try <1ms Fast-Path first
                    fast = match_fast_action(text)
                    if fast is not None and mcp is not None:
                        mcp.call(fast.tool, fast.arguments)
                        if want_speak and speaker:
                            speaker(fast.reply)
                        self._send_json(200, {"ok": True, "reply": fast.reply, "fast_path": True, "latency_ms": int((time.monotonic() - t0) * 1000)})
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
                        res = bridge.run_turn(text, tools=tools)
                        reply = (captured[-1] if captured else (getattr(res, "content", "") or "")).strip() or "收到！"
                    finally:
                        bridge.speaker = orig_speaker
                    self._send_json(200, {"ok": True, "reply": reply, "fast_path": False, "latency_ms": int((time.monotonic() - t0) * 1000)})
                except Exception as exc:
                    self._send_json(500, {"ok": False, "error": str(exc)})
                finally:
                    if life:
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
