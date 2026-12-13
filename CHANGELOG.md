# Changelog

All notable changes to **OpenPawPi** are documented here.

## [v0.2.0] - 2026-12-13

First full-sensory, plugin-ecosystem release ready for both Raspberry Pi 5 (Hiwonder PuppyPi ROS 2) and full-sensory Mac/Windows/Linux simulation.

### Added
- **Full-Sensory Voice & Vision Loop (`--mic --tts --camera`)**:
  - Push-to-talk microphone mode (`brain/mic_input.py`) with 0.7s Gemini audio transcription (`gemini-3.5-flash-lite`) and hybrid text fallback.
  - Neural Edge TTS (`zh-CN-YunxiaNeural` / `en-US-BrianMultilingualNeural`) with automatic language switching and non-blocking two-note thinking ack chime (`brain/__main__.py`).
  - Real webcam & Pi camera vision (`--camera`) + `puppy_see` multimodal scene understanding MCP tool (`vision/scene.py`).
- **Privacy-First Biometric Recognition (Sight + Voice)**:
  - Upgraded `vision/face_registry.py` with real **OpenCV YuNet + SFace 128-dim** face recognition and batch `enroll-dir` CLI (stores mathematical embeddings only; raw photos never leave local disk).
  - Added local **24-dim Speaker Voiceprint Recognition** (`audio/voice_registry.py`) with `puppy_enroll_voice` / `puppy_recognize_voice` / `puppy_list_voices` MCP tools and automatic speaker identification in `--mic` mode.
- **Emote-to-Action Bridge & Auto-Model Discovery**:
  - 3-layer stage-direction cleaning & emote-to-MCP action mapping (`brain/emote_bridge.py`).
  - Automatic Gemini Flash model discovery on HTTP 404 (`brain/router.py`) + `certifi` SSL support + multi-round wire-format tool-calling fix + Ollama offline fallback.
- **Universal Owner RBAC (`brain/owner_rbac.py`)**:
  - Multi-owner permission model (`rename`, `edit_personality`, `manage_skills`, `enroll_family`, `manage_owners`) with exclusive rename lock (`puppy_set_name`, `puppy_get_identity`, `puppy_check_permission`).
- **Three-Repo Open Skill Ecosystem**:
  - Launched official community skills registry [`kevin8864/openpawpi-skills`](https://github.com/kevin8864/openpawpi-skills) with 3-file starter template and CI validator.
  - Official Template Skill #1 (`geoguessr_area_code`): upgraded to **all 346 active US area codes** across 50 states + DC with `easy`/`medium`/`hard`/`all` tiers.
  - Official Template Skill #2 (`weather_lookup`): free live global weather & daily forecast via Open-Meteo (zero API key).
  - Live per-turn MCP tool refresh for true zero-restart skill hot-reload (`puppy_reload`).
- **Multilingual Docs & GitHub Pages**:
  - 100% 6-language (`zh`, `en`, `ja`, `es`, `de`, `fr`) interactive web docs (`index.html`, `architecture.html`, `kids_guide.html`, `advanced_ai_guide.html`) live at `https://kevin8864.github.io/openpawpi/`.
  - Pi 5 WiFi + iPhone hotspot failover guide and Day 1 vs. Day 2+ deployment docs.

### Verification
- **86 / 86** unit tests passing (`python3 -m unittest discover -s tests -p "test_*.py"`).
- Verified offline wheel install & MCP tool discovery inside native `linux/arm64` Debian 12 Bookworm container.
