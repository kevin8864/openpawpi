<p align="center">
  <img src="docs/assets/openpawpi_youtube_banner.png" alt="OpenPawPi — Embodied AI · Robotics · AR Arena" width="100%" />
</p>

# 🐕 OpenPawPi

**English** | [中文](README_zh.md)

**OpenPawPi (PawPi / 帕皮)** is an open-source, **edge-first Embodied AI OS** for **affordable desktop robots** — battle-tested on **Hiwonder PuppyPi (Raspberry Pi 5)** and cleanly separated via a thin Hardware Adapter layer so the same brain can power **Microduck (Open Duck Mini)** and other Linux/SBC companion robots.

It turns standalone ROS demos into an always-on, biologically lifelike, privacy-first home companion with **near-$0 monthly API cost** — designed so **parents and kids can build together**.

## ⚡ Edge-First Hybrid Architecture (Near-$0 API Cost)

Unlike cloud-only AI robots that burn $50–$100/month streaming audio/video to cloud APIs, **90%+ of OpenPawPi runs 100% locally on Raspberry Pi 5**:

| Capability | Where It Runs | Latency / Cost |
|---|---|---|
| **Offline Bilingual STT** (`sherpa-onnx` SenseVoice INT8) | 🟢 **100% Local on Pi 5** | ~100–400ms · **$0** |
| **Instant Action Commands** (stand, sit, walk, wave, sleep) | 🟢 **100% Local Fast-Path** | `<1ms` · **$0** |
| **Lifelikeness Engine** (3-state nap/alert/pet + RGB eyes + IMU fall guard) | 🟢 **100% Local on Pi 5** | Real-time · **$0** |
| **Face ID + Voiceprint Memory + AR Object Detection** | 🟢 **100% Local on Pi 5** | Local ONNX/OpenCV · **$0** |
| **0ms Cached Phrases + Offline Kokoro v1.1-zh Bilingual TTS** | 🟢 **100% Local on Pi 5** | 0ms / local · **$0** |
| **Mobile PWA Web Chat (`:8090`)** | 🟢 **100% Local / Tailscale** | Zero extra tokens · **$0** |
| **Open-Ended Chat & Scene Q&A (`puppy_see`)** | ☁️ **On-Demand Cloud LLM** (Gemini Flash / OpenAI / DeepSeek / Qwen) → **Offline Ollama fallback** | Free tier / ~$0/mo |

## ✨ Architecture

```text
[Mic (Offline SenseVoice INT8 + Voiceprint) · Camera (YuNet+SFace) · I2C RGB Sonar · IMU FallGuard]
                                      │
                                      ▼
┌──────────────────────────────────────────────────────────┐
│  Universal Brain (85% Hardware-Agnostic): brain/ + autonomy/
│  • <1ms Local Fast-Path + 3-State Lifelikeness Engine    │
│  • On-Demand Cloud LLM (Gemini/OpenAI/DeepSeek) + Ollama │
│  • Unified Voice (0ms Cache + Edge-TTS + Kokoro Offline) │
│  • Mobile PWA Web Chat (:8090) + Hot-Reload Skills       │
└───────────────────────────┬──────────────────────────────┘
                            │ Standard MCP (JSON-RPC 2.0 Stdio · 20+ Tools)
                            ▼
┌──────────────────────────────────────────────────────────┐
│  Thin Robot Hardware Adapter (15% Body-Specific):        │
│  • Laptop Sim: --backend mock --mic --tts --camera       │
│  • PuppyPi Pi 5: rosbridge (/puppy_control/velocity/autogait)
│  • Future Desktop Bots: Microduck / Open Duck Mini / Pi 5│
└──────────────────────────────────────────────────────────┘
```

### Three-Repo Open Ecosystem
- **`openpawpi`** (this repo): Core Embodied AI OS, MCP server, Lifelikeness Engine, vision/voiceprint/RBAC, Mobile Web Chat, **110 unit tests**, 6-language [interactive docs](https://openpawpi.github.io/openpawpi/), and built-in skills.
- **[`openpawpi-skills`](https://github.com/openpawpi/openpawpi-skills)**: Official community skills & Sim-to-Real RL motion policy registry (`registry.json`), 3-file plugin starter template, and automated CI PR validator.
- **`openpawpi-memory`** (Private) + optional LAN `rsync`: Stores family profiles, `owners.json` permissions, and mathematical face/voiceprint embeddings only (zero raw photos or audio uploaded).

See [CHANGELOG.md](CHANGELOG.md) for full `v0.2.0` release highlights.

## 🚀 Quick Start (Mac / Windows / VSCode — No Robot Required)

```bash
# 1. Run full unit test suite (110 tests, zero external deps required)
python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. Full-sensory simulator (real webcam + mic + neural voice + mocked 4 legs)
export GEMINI_API_KEY="your-key"
python3 -m brain --backend mock --mic --tts --camera

# 3. Switch Cloud LLM Provider (Gemini / OpenAI / DeepSeek / Qwen / OpenRouter / Groq / Offline Ollama)
export OPENPAWPI_LLM_PROVIDER=deepseek   # or: gemini | openai | qwen | openrouter | groq | ollama
export DEEPSEEK_API_KEY="your-key"       # or: GEMINI_API_KEY | OPENAI_API_KEY | DASHSCOPE_API_KEY | OPENROUTER_API_KEY | GROQ_API_KEY
python3 -m brain --backend mock --tts

# 4. 100% Offline via local Ollama (zero API key, auto-prewarmed in RAM)
OLLAMA_MODEL=qwen3.5:2b python3 -m brain --backend mock --offline --once "Hi PawPi, wave!"
```

### 🌐 Supported Cloud & Local LLM Providers

| `OPENPAWPI_LLM_PROVIDER` | Default Model | API Key Env Var | Direct Audio Input | Notes |
|---|---|---|---|---|
| `gemini` *(default)* | `gemini-3.5-flash-lite` | `GEMINI_API_KEY` | ✅ Single-pass | Free tier, ultra-fast, auto-discovers latest Flash |
| `openai` | `gpt-4o-mini` | `OPENAI_API_KEY` | — | Standard OpenAI endpoint |
| `deepseek` | `deepseek-chat` | `DEEPSEEK_API_KEY` | — | Direct access in mainland China, low cost |
| `qwen` | `qwen-turbo` | `DASHSCOPE_API_KEY` | — | Alibaba DashScope, direct access in China |
| `openrouter` | `google/gemini-2.5-flash` | `OPENROUTER_API_KEY` | — | 100+ models via one key |
| `groq` | `llama-3.3-70b-versatile` | `GROQ_API_KEY` | — | Ultra-low latency LPU inference |
| `ollama` | `qwen3.5:2b` | *(none)* | — | 100% offline local fallback (auto-failover if cloud drops) |

*(Any custom OpenAI-compatible endpoint also works via `OPENPAWPI_CLOUD_URL`, `OPENPAWPI_CLOUD_API_KEY`, and `OPENPAWPI_CLOUD_MODEL`.)*

## 🧒 Kids & Beginners Guide

Open [`docs/kids_guide.html`](docs/kids_guide.html) in any browser for an interactive, offline-friendly guide designed for young Python beginners using VSCode (with an animated PawPi simulator, mini Python playground, and 4-level roadmap).

## 🤖 Deploy to Raspberry Pi 5 (PuppyPi)

```bash
# From Mac -> Pi5 (add --with-wheels to include offline wheels/pi5)
PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh

# On Pi5: install & run hardware smoke test
ssh ubuntu@puppypi.local "cd ~/openpawpi && ./deploy/install_pi5.sh && python3 deploy/smoke_test_pi5.py --motion-check"
```

### 📶 WiFi Auto-Connect (PuppyPi Home LAN + iPhone Hotspot Backup)

Keep WiFi credentials **only on the Pi 5 OS** (never commit them to Git):

1. **Step 1 — First-Time Home WiFi (No CLI / No `sudo` needed!)**:
   - Out of the box, PuppyPi boots in AP Hotspot mode (`HW-xxxxxx`, no internet).
   - Open the official **WonderPi mobile app** → select PuppyPi → tap **`+`** → **LAN Mode** → enter your home WiFi password → connect once. PuppyPi remembers your home WiFi across reboots automatically (and resolves on Mac as `pi@raspberrypi.local`).
2. **Step 2 — Optional Backup iPhone Hotspot (via `nmcli` on Pi 5)**:
   - Once on home WiFi, you can add a secondary mobile hotspot profile *without* dropping your current SSH connection (`sudo` is required by Raspberry Pi OS NetworkManager):

```bash
# Raise home WiFi priority (10) and add backup iPhone hotspot (priority 5)
sudo nmcli con modify "YOUR_HOME_WIFI" connection.autoconnect yes connection.autoconnect-priority 10
sudo nmcli con add type wifi ifname wlan0 con-name "MyHotspot" ssid "MyHotspot" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "HOTSPOT_PASSWORD" \
  connection.autoconnect yes connection.autoconnect-priority 5
```

> **iPhone Hotspot Tips for Raspberry Pi 5**:
> 1. Enable **Settings → Personal Hotspot → Maximize Compatibility** (forces 2.4 GHz WPA2).
> 2. Use a simple ASCII hotspot name with **no spaces or curly apostrophes** (avoid default `Alex’s iPhone`; use e.g. `MyHotspot`).
> 3. Keep the iPhone on the **Personal Hotspot** screen for ~15 seconds while the Pi 5 boots so it broadcasts SSID cleanly.
> 4. Even with zero internet, OpenPawPi automatically falls back to local Ollama + local face recognition + local skill plugins.

## 🔄 Day 1 vs. Day 2+ Operations & Adding Skills

| Scenario | What to Run | Time | Notes |
|---|---|---|---|
| **Day 1 (First Unboxing)** | `PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh` (add `--with-wheels` for offline Pi) | ~1 min | Syncs code, creates `.venv`, installs dependencies, and sets up `systemd` auto-start natively on Pi 5 (no Docker overhead on hardware). |
| **Day 2+ (Core Code Updates)** | `PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh` | ~2 sec | Incremental `rsync` copies only changed files — existing `.venv` dependencies are kept, no full reinstall. |
| **Add / Update Skills (Online via GitHub)** | Browse [openpawpi-skills](https://github.com/openpawpi/openpawpi-skills) & install: `python3 -m skills_loader install https://github.com/<user>/<skill-repo>`<br>Or push to your private `openpawpi-memory` repo and say **"reload skills"** (`puppy_reload(pull_git=true)`) | Instant | Zero-restart hot-reload! Pulls latest skills from GitHub and registers new MCP tools live while the robot stays awake. |
| **Add Skills (Offline / School Demo)** | `python3 -m skills_loader install ./my-local-skill` then say **"reload skills"** (`puppy_reload(pull_git=false)`) | Instant | Works with zero internet; loads local skill folders directly without restarting. |
| **Laptop Full-Sensory Simulator** | `python3 -m brain --backend mock --mic --tts --camera` | Instant | Real webcam + real microphone + neural voice + mocked 4 legs on macOS/Linux/Windows. |

## 🧪 Development Workflow

1. Create a feature branch (`git checkout -b <name>/<feature>`).
2. Develop and test locally using `--backend mock`.
3. Open a Pull Request — GitHub Actions automatically runs unit tests and shell syntax checks.
4. Merge to `main` and deploy to PuppyPi.

## 📄 License

**Dual-Licensed: AGPL-3.0 + Commercial / Institutional License**

- **Personal / Hobbyist Use**: Free under the [GNU AGPL-3.0](LICENSE).
- **Schools, STEM Training Centers & Commercial Use**: Requires a paid license if used in institutional/commercial products or courses without open-sourcing derivatives under AGPL-3.0 — see [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md).
