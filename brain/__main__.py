"""Command line voice bridge."""
import argparse
import math
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from .router import HybridLLMRouter
from .voice_bridge import MCPStdioClient, VoiceBridge
from .emote_bridge import clean_for_tts
from .mic_input import listen_once

DEFAULT_EDGE_VOICE_ZH = "zh-CN-YunxiaNeural"
DEFAULT_EDGE_VOICE_EN = "en-US-BrianMultilingualNeural"


def _clean_for_tts(text: str) -> str:
    return clean_for_tts(text)


def _speak_edge_tts(text: str, platform_name: str, runner) -> bool:
    """Speak via Microsoft Edge neural TTS (free, human-like, no API key)."""
    cleaned = _clean_for_tts(text)
    if not cleaned:
        return True
    venv_edge = Path(sys.executable).resolve().parent / "edge-tts"
    edge_cmd = (
        [str(venv_edge)]
        if venv_edge.is_file()
        else ([shutil.which("edge-tts")] if shutil.which("edge-tts") else [sys.executable, "-m", "edge_tts"])
    )
    player = (
        shutil.which("afplay")
        if platform_name == "darwin"
        else (shutil.which("ffplay") or shutil.which("mpg123") or shutil.which("paplay") or shutil.which("aplay"))
    )
    if not player:
        return False

    is_zh = bool(re.search(r"[\u4e00-\u9fff]", cleaned))
    voice = (
        os.getenv("OPENPAWPI_TTS_VOICE_ZH", DEFAULT_EDGE_VOICE_ZH)
        if is_zh
        else os.getenv("OPENPAWPI_TTS_VOICE_EN", DEFAULT_EDGE_VOICE_EN)
    )
    tmp_path = None
    wav_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_path = tf.name
        runner(
            [*edge_cmd, "--voice", voice, "--text", cleaned, "--write-media", tmp_path],
            check=True,
            timeout=15,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # On Linux/Pi 5, paplay/aplay via ffmpeg WAV respects PulseAudio @DEFAULT_SINK@ cleanly over headless SSH
        ffmpeg_bin = shutil.which("ffmpeg")
        paplay_bin = shutil.which("paplay")
        if platform_name != "darwin" and ffmpeg_bin and paplay_bin:
            wav_path = tmp_path + ".wav"
            runner(
                [ffmpeg_bin, "-y", "-i", tmp_path, "-ar", "48000", "-ac", "1", wav_path],
                check=True,
                timeout=15,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            runner([paplay_bin, wav_path], check=True, timeout=60)
            return True
        play_cmd = [player, tmp_path]
        if Path(player).name == "ffplay":
            play_cmd = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", tmp_path]
        runner(play_cmd, check=True, timeout=60)
        return True
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        for p in (tmp_path, wav_path):
            if p:
                try:
                    Path(p).unlink(missing_ok=True)
                except OSError:
                    pass


def speak_local(text: str, platform_name=None, runner=None, prefer_neural=None) -> bool:
    """Print text and speak via neural edge-tts (primary) with macOS say fallback."""
    print(text)
    platform_name = platform_name or platform.system().lower()
    use_neural = (runner is None) if prefer_neural is None else bool(prefer_neural)
    runner = runner or subprocess.run

    if use_neural and _speak_edge_tts(text, platform_name, runner):
        return True

    if platform_name != "darwin" or not shutil.which("say"):
        return False
    args = ["say"]
    if re.search(r"[\u4e00-\u9fff]", text):
        try:
            runner(["say", "-v", "Tingting", text], check=True)
            return True
        except (OSError, subprocess.SubprocessError):
            args = ["say", text]
    try:
        runner(args + ([text] if args == ["say"] else []), check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def _ensure_chime_wav() -> Path:
    """Create a gentle two-note puppy thinking chime (C5 -> E5, ~0.16s) once in temp."""
    path = Path(tempfile.gettempdir()) / "openpawpi_ack_chime.wav"
    if path.exists() and path.stat().st_size > 100:
        return path
    sr = 22050
    frames = bytearray()
    for freq, dur in ((523.25, 0.07), (659.25, 0.09)):
        n = int(sr * dur)
        for i in range(n):
            env = min(1.0, i / 160.0, (n - 1 - i) / 220.0)
            sample = int(9000 * env * math.sin(2.0 * math.pi * freq * i / sr))
            frames.extend(struct.pack("<h", sample))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    return path


def play_thinking_chime(platform_name=None, spawner=None) -> bool:
    """Play a non-blocking soft ack chime so the user knows PawPi is thinking."""
    platform_name = platform_name or platform.system().lower()
    player = (
        shutil.which("afplay")
        if platform_name == "darwin"
        else (shutil.which("paplay") or shutil.which("aplay") or shutil.which("ffplay"))
    )
    if not player:
        return False
    try:
        chime = str(_ensure_chime_wav())
        cmd = [player, chime]
        if Path(player).name == "ffplay":
            cmd = [player, "-nodisp", "-autoexit", "-loglevel", "quiet", chime]
        (spawner or subprocess.Popen)(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description="OpenPawPi voice/text bridge")
    parser.add_argument("--once", help="Run a single turn and exit")
    parser.add_argument("--backend", choices=["mock", "ros2", "auto"], default="auto")
    parser.add_argument("--offline", action="store_true", help="Force local Ollama fallback")
    parser.add_argument("--tts", action="store_true", help="Speak replies locally")
    parser.add_argument("--mic", action="store_true", help="Listen via microphone (push-to-talk) with Gemini audio transcription")
    parser.add_argument("--camera", action="store_true", help="Use real webcam/Pi camera even with --backend mock")
    args = parser.parse_args()

    workspace = Path(__file__).resolve().parents[1] / "workspace"
    router = HybridLLMRouter(force_offline=args.offline)
    mode_desc = (
        f"offline ollama ({router.ollama_model})"
        if args.offline or not router.gemini_key
        else f"cloud gemini ({router.gemini_model}) -> fallback ollama ({router.ollama_model})"
    )
    print(f"[openpawpi] backend={args.backend} camera={'opencv' if args.camera else 'default'} llm={mode_desc}", file=sys.stderr)

    with MCPStdioClient(backend=args.backend, camera="opencv" if args.camera else None) as mcp:
        tools = mcp.tools()
        bridge = VoiceBridge(
            router=router,
            tool_executor=mcp.call,
            workspace=workspace,
            speaker=(lambda msg: speak_local(msg)) if args.tts else print,
        )
        if args.once:
            res = bridge.run_turn(args.once, tools=tools)
            if not args.offline and res and res.fallback_reason:
                print(f"[openpawpi] fallback to {res.provider} ({res.model}): {res.fallback_reason}", file=sys.stderr)
            return
        last_fallback = None
        voice_registry = None
        if args.mic:
            from audio.voice_registry import VoiceRegistry
            voice_registry = VoiceRegistry(workspace / "voices")
        while True:
            try:
                if args.mic:
                    user_text = listen_once(router, voice_registry=voice_registry, direct_audio=not args.offline)
                    if user_text is None:
                        break
                else:
                    user_text = input("> ").strip()
                if not user_text:
                    continue
                if args.tts:
                    print("💭 Thinking...", flush=True)
                    play_thinking_chime()
                tools = mcp.tools()
                res = bridge.run_turn(user_text, tools=tools)
                if not args.offline and res and res.fallback_reason and res.fallback_reason != last_fallback:
                    last_fallback = res.fallback_reason
                    print(f"[openpawpi] fallback to {res.provider} ({res.model}): {res.fallback_reason}", file=sys.stderr)
            except (EOFError, KeyboardInterrupt):
                break


if __name__ == "__main__":
    main()
