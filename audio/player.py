"""Cross platform audio playback with a deterministic mock backend."""
from pathlib import Path
import platform
import shutil
import subprocess
import threading
import time
import json
from typing import Callable, Optional


class AudioPlayer:
    def __init__(self, audio_dir: Path | str = "workspace/audio", mode: str = "auto", spawner=None):
        if mode not in {"auto", "mock"}:
            raise ValueError("mode must be 'auto' or 'mock'")
        self.audio_dir = Path(audio_dir).expanduser().resolve()
        self.spawner = spawner
        self._proc = None
        self._dance_stop = threading.Event()
        self.current_song: Optional[str] = None
        self._backend = "mock"
        self._command = None
        if mode == "auto":
            self._command = self._find_command()
            if self._command:
                self._backend = self._command[0]
        self.mode = mode

    def _find_command(self):
        if platform.system() == "Darwin":
            candidates = [("afplay", "afplay")]
        else:
            candidates = [(n, n) for n in ("paplay", "aplay", "ffplay")]
        for name, cmd in candidates:
            if shutil.which(cmd):
                return (name, cmd)
        return None

    def list_songs(self) -> list[str]:
        if not self.audio_dir.exists():
            return []
        return sorted(p.name for p in self.audio_dir.iterdir()
                      if p.is_file() and not p.is_symlink() and p.suffix.lower() in {".wav", ".mp3", ".ogg"})

    def _resolve_song(self, song_name: str) -> Path:
        raw_name = (song_name or "").strip()
        candidate = Path(raw_name)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError("song path must stay within audio directory")
        # Friendly stem/substring match if LLM omitted file extension (e.g. "小苹果" -> "小苹果.mp3")
        if candidate.suffix.lower() not in {".wav", ".mp3", ".ogg"}:
            needle = raw_name.lower().replace(" ", "_")
            songs = self.list_songs()
            matched = next((s for s in songs if Path(s).stem.lower().replace(" ", "_") == needle), None)
            if matched is None and needle:
                matched = next((s for s in songs if needle in s.lower().replace(" ", "_")), None)
            if matched is None:
                raise ValueError("unsupported audio extension")
            candidate = Path(matched)
        raw = self.audio_dir / candidate
        if raw.is_symlink():
            raise ValueError("symlink audio paths are not allowed")
        path = raw.resolve()
        try:
            path.relative_to(self.audio_dir)
        except ValueError:
            raise ValueError("song path must stay within audio directory")
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(song_name)
        return path

    def play_song(self, song_name: str, blocking: bool = False, timeout: float = 300.0) -> dict:
        path = self._resolve_song(song_name)
        self.stop()
        self.current_song = path.name
        if self._backend == "mock":
            status = self.get_status()
            return status
        if path.suffix.lower() == ".mp3" and platform.system() != "Darwin" and shutil.which("ffplay"):
            command = [shutil.which("ffplay"), "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
        elif self._command[0] == "ffplay":
            command = [self._command[1], "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
        else:
            command = [self._command[1], str(path)]
        try:
            self._proc = (self.spawner or subprocess.Popen)(command)
        except Exception:
            self._proc = None
            self._backend = "mock"
        if blocking and self._proc is not None:
            self._proc.wait(timeout=timeout)
            self._proc = None
            self.current_song = None
        return self.get_status()

    def stop(self) -> dict:
        self._dance_stop.set()
        if self._proc is not None:
            try:
                if self._proc.poll() is None:
                    self._proc.terminate()
                    try:
                        self._proc.wait(timeout=2)
                    except (subprocess.TimeoutExpired, OSError):
                        if hasattr(self._proc, "kill"):
                            try: self._proc.kill()
                            except OSError: pass
                        try: self._proc.wait(timeout=2)
                        except (subprocess.TimeoutExpired, OSError): pass
            finally:
                self._proc = None
        self.current_song = None
        return self.get_status()

    def sing_and_dance(self, song_name: str, action_runner: Optional[Callable] = None,
                       action_name: str = "moonwalk", max_dance_s: float = 25.0) -> dict:
        status = self.play_song(song_name)
        action_result = None
        if action_runner is not None:
            if self._backend == "mock" or self._proc is None:
                try:
                    action_result = action_runner(action_name)
                except Exception as exc:
                    self.stop()
                    return {"success": False, "error": str(exc), "song": song_name, "action": action_name}
            else:
                self._dance_stop = threading.Event()
                stop_ev = self._dance_stop
                proc = self._proc
                routine = [action_name, "wave", "nod", "moonwalk"]

                def _dance_loop() -> None:
                    t0 = time.monotonic()
                    step = 0
                    while not stop_ev.is_set() and proc.poll() is None and (time.monotonic() - t0) < max_dance_s:
                        move = routine[step % len(routine)]
                        try:
                            action_runner(move)
                        except Exception:
                            break
                        step += 1
                        if stop_ev.wait(0.6):
                            return
                    if not stop_ev.is_set():
                        try:
                            action_runner("bow")
                        except Exception:
                            pass

                threading.Thread(target=_dance_loop, daemon=True, name="openpawpi-dance-loop").start()
                action_result = {"choreography": routine, "curtain_call": "bow"}
        status = self.get_status()
        status["action"] = action_name
        if action_result is not None:
            try:
                json.dumps(action_result)
                status["action_result"] = action_result
            except (TypeError, ValueError):
                status["action_result"] = str(action_result)
        return status

    def get_status(self) -> dict:
        playing = self.current_song is not None
        if self._proc is not None:
            try:
                playing = self._proc.poll() is None
                if not playing:
                    self._proc = None
                    self.current_song = None
            except Exception:
                playing = True
        return {"backend": self._backend, "playing": playing,
                "current_song": self.current_song}
