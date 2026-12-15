"""Voice/text bridge with bounded history and MCP stdio tools."""
import json
import subprocess
import sys
import threading
from .nanobot_config import load_persona
from .router import HybridLLMRouter
from .emote_bridge import parse_emotes_and_clean

_MOTION_TOOLS = {"puppy_run_action", "puppy_set_pose", "puppy_express_emotion", "puppy_move", "puppy_sing_and_dance"}

class MCPStdioClient:
    def __init__(self, backend="auto", command=None, camera=None):
        command = command or sys.executable
        args = [command, "-m", "mcp_server", "--backend", backend]
        if camera: args += ["--camera", camera]
        self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self._lock = threading.Lock()
        self.request_id = 0
        self._request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "openpawpi", "version": "1.0"}})
        self._notify("notifications/initialized", {})
    def _request(self, method, params):
        with self._lock:
            self.request_id += 1
            req_id = self.request_id
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}) + "\n"); self.process.stdin.flush()
            response = json.loads(self.process.stdout.readline())
            if response.get("id") != req_id: raise RuntimeError("MCP JSON-RPC response id mismatch")
            if "error" in response: raise RuntimeError(f"MCP error: {response['error']}")
            return response
    def _notify(self, method, params):
        with self._lock:
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params}) + "\n"); self.process.stdin.flush()
    def tools(self):
        result = self._request("tools/list", {}).get("result", {}).get("tools", [])
        return [{"type": "function", "function": {"name": x["name"], "description": x.get("description", ""), "parameters": x.get("inputSchema", {"type": "object", "properties": {}})}} for x in result]
    def call(self, name, arguments):
        return self._request("tools/call", {"name": name, "arguments": arguments}).get("result", {})
    def close(self):
        if self.process.poll() is None: self.process.terminate()
    def __enter__(self): return self
    def __exit__(self, *_): self.close()

class VoiceBridge:
    def __init__(self, router=None, tool_executor=None, speaker=print, max_rounds=4, max_history=12, workspace=None):
        self.router = router or HybridLLMRouter(); self.tool_executor = tool_executor or (lambda name, args: {"ok": False, "error": "no executor"}); self.speaker, self.max_rounds, self.max_history = speaker, max_rounds, max_history; self.history = []; self.system_prompt = load_persona(workspace) if workspace else ""
    def clear_history(self): self.history.clear()
    def run_turn(self, text, tools=None):
        messages = ([{"role": "system", "content": self.system_prompt}] if self.system_prompt else []) + self.history + [{"role": "user", "content": text}]
        result = None
        explicit_motion = False
        for _ in range(self.max_rounds):
            result = self.router.complete(messages, tools)
            if not result.tool_calls:
                spoken, emote_actions = parse_emotes_and_clean(result.content)
                if not explicit_motion:
                    for name, args in emote_actions:
                        try:
                            self.tool_executor(name, args)
                        except Exception:
                            pass
                spoken = spoken or result.content
                self.speaker(spoken)
                result.content = spoken
                history_user = text if isinstance(text, str) else "[Spoken voice message]"
                self.history = (self.history + [{"role": "user", "content": history_user}, {"role": "assistant", "content": spoken}])[-self.max_history:]; return result
            wire_calls = []
            for call in result.tool_calls:
                c = dict(call)
                if isinstance(c.get("function"), dict):
                    fn = dict(c["function"])
                    if not isinstance(fn.get("arguments", ""), str):
                        fn["arguments"] = json.dumps(fn["arguments"], ensure_ascii=False)
                    c["function"] = fn
                wire_calls.append(c)
            messages.append({"role": "assistant", "content": result.content, "tool_calls": wire_calls})
            for call in result.tool_calls:
                function = call.get("function", call); arguments = function.get("arguments", {})
                if function.get("name") in _MOTION_TOOLS:
                    explicit_motion = True
                if isinstance(arguments, str):
                    try: arguments = json.loads(arguments)
                    except json.JSONDecodeError: arguments = {"ok": False, "error": "invalid tool arguments"}
                try:
                    tool_output = self.tool_executor(function["name"], arguments)
                except Exception as exc:
                    tool_output = {"ok": False, "error": str(exc)}
                messages.append({"role": "tool", "tool_call_id": call.get("id", function["name"]), "content": str(tool_output)})
        return result
