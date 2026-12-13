import base64, io, json, os, threading, time, urllib.error, urllib.request, wave
from typing import Optional

from .router import _ssl_context, discover_latest_gemini_flash

DEFAULT_STT_MODEL = "gemini-3.5-flash-lite"

def encode_wav_bytes(pcm_bytes: bytes, sample_rate: int = 16000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sample_rate); wf.writeframes(pcm_bytes)
    return out.getvalue()

def record_wav_push_to_talk(sample_rate: int = 16000, max_seconds: float = 20.0) -> bytes:
    try:
        import sounddevice
    except ImportError:
        raise RuntimeError("sounddevice is not installed; install it to use microphone input")
    chunks = []; limit = int(max_seconds * sample_rate * 2); total = [0]
    def callback(indata, frames, time_info, status):
        if total[0] < limit:
            data = bytes(indata)[:limit-total[0]]; chunks.append(data); total[0] += len(data)
    with sounddevice.RawInputStream(samplerate=sample_rate, channels=1, dtype="int16", callback=callback):
        print("🔴 Listening... speak now, then press Enter to stop", flush=True)
        input()
    raw = b"".join(chunks)
    if len(raw) < int(sample_rate * 2 * 0.15):
        return b""
    return encode_wav_bytes(raw, sample_rate)


def build_direct_audio_content(wav_bytes: bytes, speaker_prefix: str = "") -> list[dict]:
    """Build single-pass OpenAI/Gemini multimodal content with inline WAV audio (skips separate STT call)."""
    prompt = (
        f"{speaker_prefix}Listen to the user's spoken audio and reply naturally in the same language. "
        "Use tools whenever helpful (e.g. weather, volume, quizzes, vision). "
        "If the audio is silent or unintelligible, politely ask them to repeat."
    )
    return [
        {"type": "text", "text": prompt},
        {"type": "input_audio", "input_audio": {"data": base64.b64encode(wav_bytes).decode(), "format": "wav"}},
    ]

def transcribe_wav_gemini(wav_bytes: bytes, api_key: str, model: str = DEFAULT_STT_MODEL, timeout: float = 20.0) -> tuple[str, str]:
    def call(name):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent"
        payload = {"contents": [{"parts": [{"text": "Transcribe the spoken audio accurately in its original language (Chinese, English, or mixed). Output ONLY the transcription text, nothing else. If silent or unintelligible, output empty string."}, {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav_bytes).decode()}}]}]}
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": api_key})
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r: return json.loads(r.read().decode())
    used = model
    try: data = call(used)
    except urllib.error.HTTPError as exc:
        if exc.code != 404: raise
        discovered = discover_latest_gemini_flash(api_key)
        if not discovered or discovered == used: raise
        used = discovered; data = call(used)
    try: text = data["candidates"][0]["content"]["parts"][0].get("text", "")
    except (KeyError, IndexError, TypeError): text = ""
    return text.strip(), used

def listen_once(router, input_fn=input, voice_registry=None, direct_audio: bool = False):
    try: value = input_fn("🎤 [Enter=talk, or type text, or exit] > ").strip()
    except (EOFError, KeyboardInterrupt): return None
    if value.lower() in ("exit", "quit"): return None
    if value: return value
    if not getattr(router, "gemini_key", ""):
        print("Gemini API key is required for microphone transcription.", flush=True); return ""
    stt_model = os.getenv("OPENPAWPI_STT_MODEL", DEFAULT_STT_MODEL)
    speaker_prefix = ""
    try:
        wav = record_wav_push_to_talk()
        if not wav:
            print("⚠️ Recording too short — press Enter, speak, then press Enter again.", flush=True)
            return ""
        if voice_registry is not None:
            match = voice_registry.recognize(wav)
            if match.get("recognized"):
                lang_part = f", preferred_language: {match['preferred_language']}" if match.get("preferred_language") else ""
                print(f"🪪 Speaker: {match['name']} ({match['confidence']:.2f})", flush=True)
                speaker_prefix = f"[Speaker: {match['name']}, role: {match.get('role', 'guest')}{lang_part}] "
        if direct_audio and not getattr(router, "force_offline", False):
            return build_direct_audio_content(wav, speaker_prefix)
        print("⏹️ Transcribing...", flush=True)
        transcript, _ = transcribe_wav_gemini(wav, router.gemini_key, stt_model)
    except (EOFError, KeyboardInterrupt):
        return None
    except Exception as exc:
        print(f"Microphone transcription error: {exc}", flush=True); return ""
    if not transcript:
        print("🤷 Didn't catch any speech, please try again.", flush=True)
        return ""
    print(f"🗣️ {transcript}", flush=True); return f"{speaker_prefix}{transcript}"
