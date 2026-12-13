"""Gemini first, Ollama fallback LLM router."""
import json, os, re, ssl, threading, urllib.request, urllib.error
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()

def discover_latest_gemini_flash(api_key: str, timeout: float = 10.0) -> Optional[str]:
    url = "https://generativelanguage.googleapis.com/v1beta/models"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as response:
        data = json.loads(response.read().decode())
    candidates = []
    fallback = None
    for model in data.get("models", []):
        name = model.get("name", "")
        methods = model.get("supportedGenerationMethods", [])
        if "generateContent" not in methods:
            continue
        short = name.removeprefix("models/")
        if short == "gemini-flash-latest":
            fallback = short
        match = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash", short)
        if match:
            version = tuple(int(part) for part in match.group(1).split("."))
            candidates.append((version, short))
    return max(candidates, default=((), None))[1] or fallback


@dataclass
class RouterResponse:
    content: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    provider: str = ""
    model: str = ""
    fallback_reason: Optional[str] = None

class HybridLLMRouter:
    def __init__(self, *, timeout: float = 30, force_offline: bool = False):
        self.timeout, self.force_offline = timeout, force_offline
        self.gemini_key = os.getenv("GEMINI_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self._discovered_model = False
        self._model_lock = threading.Lock()
        self.gemini_url = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen3.5:2b")

    def _post(self, url, payload, headers=None):
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type":"application/json", **(headers or {})})
        ctx = _ssl_context() if url.startswith("https://") else None
        with urllib.request.urlopen(req, timeout=self.timeout, context=ctx) as r:
            return json.loads(r.read().decode())

    def _parse(self, data, provider, model, reason=None):
        choices = data.get("choices") or []
        msg = choices[0].get("message", {}) if choices else {}
        if not msg and "message" in data: msg = data["message"]
        content = msg.get("content", "") or ""
        calls = msg.get("tool_calls", []) or []
        for call in calls:
            function = call.get("function", call)
            args = function.get("arguments", {})
            if isinstance(args, str):
                try: function["arguments"] = json.loads(args)
                except json.JSONDecodeError: function["arguments"] = args
        return RouterResponse(content, calls, provider, model, reason)

    def complete(self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None) -> RouterResponse:
        reason = None
        if not self.force_offline and self.gemini_key:
            with self._model_lock:
                current_model = self.gemini_model
            try:
                payload = {"model": current_model, "messages": messages}
                if tools: payload["tools"] = tools
                return self._parse(self._post(self.gemini_url, payload, {"Authorization": f"Bearer {self.gemini_key}"}), "gemini", current_model)
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503, 504):
                    try:
                        import time as _time
                        _time.sleep(0.6)
                        return self._parse(self._post(self.gemini_url, payload, {"Authorization": f"Bearer {self.gemini_key}"}), "gemini", current_model)
                    except Exception as retry_exc:
                        reason = str(retry_exc)
                else:
                    should_discover = False
                    if exc.code == 404:
                        with self._model_lock:
                            if not self._discovered_model:
                                self._discovered_model = True
                                should_discover = True
                    if should_discover:
                        try:
                            discovered = discover_latest_gemini_flash(self.gemini_key, timeout=min(self.timeout, 10.0))
                            if discovered and discovered != current_model:
                                with self._model_lock:
                                    self.gemini_model = discovered
                                payload = {"model": discovered, "messages": messages}
                                if tools: payload["tools"] = tools
                                return self._parse(self._post(self.gemini_url, payload, {"Authorization": f"Bearer {self.gemini_key}"}), "gemini", discovered)
                            reason = str(exc)
                        except Exception as retry_exc:
                            reason = str(retry_exc)
                    else:
                        reason = str(exc)
            except Exception as exc:
                reason = str(exc)
        elif not self.gemini_key:
            reason = "missing GEMINI_API_KEY"
        else:
            reason = "force_offline"
        ollama_messages = []
        for m in messages:
            if isinstance(m.get("content"), list):
                text_parts = [p.get("text", "") for p in m["content"] if isinstance(p, dict) and p.get("type") == "text"]
                ollama_messages.append({**m, "content": " ".join(text_parts).strip() or "[Audio input unavailable offline]"})
            else:
                ollama_messages.append(m)
        payload = {
            "model": self.ollama_model,
            "messages": ollama_messages,
            "stream": False,
            "think": False,
            "options": {"num_predict": 256},
        }
        if tools: payload["tools"] = tools
        try:
            data = self._post(self.ollama_url, payload)
        except Exception as first_error:
            if self.ollama_url.endswith("/api/chat"):
                try:
                    data = self._post(self.ollama_url[:-9] + "/v1/chat/completions", {"model": self.ollama_model, "messages": messages, **({"tools": tools} if tools else {})})
                except Exception as second_error:
                    raise RuntimeError(f"Gemini failed ({reason}); Ollama failed ({second_error})") from second_error
            else:
                raise RuntimeError(f"Gemini failed ({reason}); Ollama failed ({first_error})") from first_error
        return self._parse(data, "ollama", self.ollama_model, reason)
