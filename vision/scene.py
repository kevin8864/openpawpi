import base64, json, urllib.error, urllib.request

def describe_frame_gemini(frame_bytes: bytes, question: str = "", api_key: str = "", model: str = "gemini-2.5-flash-lite", timeout: float = 12.0) -> dict:
    if frame_bytes.startswith(b"OPENPAWPI_MOCK_FRAME_"):
        return {"ok": True, "mode": "mock", "description": "Mock camera frame active (start with --camera to use a real webcam)."}
    if not api_key:
        return {"ok": False, "error": "GEMINI_API_KEY is required for visual scene understanding"}
    from brain.router import _ssl_context, discover_latest_gemini_flash
    prompt = question or "Briefly describe what you see in front of you in 1-2 natural sentences."
    used_model = model
    def request(name):
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(frame_bytes).decode()}},
                    ]
                }
            ],
            "generationConfig": {
                "maxOutputTokens": 80,
                "thinkingConfig": {"thinkingBudget": 0},
            },
        }
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": api_key})
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as response:
            return json.loads(response.read().decode())
    try:
        try: data = request(used_model)
        except urllib.error.HTTPError as exc:
            if exc.code != 404: raise
            used_model = discover_latest_gemini_flash(api_key)
            if not used_model: raise
            data = request(used_model)
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = parts[0].get("text", "") if parts else ""
        return {"ok": True, "mode": "live", "model": used_model, "description": text.strip()}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
