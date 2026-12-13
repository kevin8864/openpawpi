# 🐕 OpenPawPi

**English** | [中文](README_zh.md)

**OpenPawPi (PawPi / 帕皮)** is a lightweight, open-source embodied AI robot dog framework built for **Hiwonder PuppyPi (Raspberry Pi 5 / ROS 2)**.

It turns standalone ROS 2 robot demos into an always-on, event-driven, personality-rich home companion and future personal assistant — designed so **parents and kids can build together**.

## ✨ Architecture

```text
[Mic (Voiceprint ID + 0.7s STT) · Camera (YuNet+SFace + puppy_see) · SafetyGuard]
                                      │
                                      ▼
┌──────────────────────────────────────────────────────────┐
│  Brain: brain/ + skills_loader/ + workspace/             │
│  • Primary: Gemini (auto-discovery on 404, multimodal)   │
│  • Fallback: Local Ollama (offline-ready)                │
│  • Emote-to-Action Bridge + Owner RBAC + Thinking Chime  │
│  • Zero-Restart Hot-Reload Skills (GeoGuessr 346 + Weather)
└───────────────────────────┬──────────────────────────────┘
                            │ Standard MCP (JSON-RPC 2.0 Stdio · 20+ Tools)
                            ▼
┌──────────────────────────────────────────────────────────┐
│  Body: mcp_server/ + audio/                              │
│  • Laptop Mode: --backend mock --mic --tts --camera      │
│  • Pi5 Mode: Real PuppyPi ROS 2 (/puppy_control/*)       │
└──────────────────────────────────────────────────────────┘
```

### Three-Repo Open Ecosystem
- **`openpawpi`** (this repo, Public): Core framework, ROS 2 MCP server, vision/voiceprint/RBAC engines, 86+ unit tests, 6-language [interactive docs](https://kevin8864.github.io/openpawpi/), and 2 official template skills (`geoguessr_area_code` + `weather_lookup`).
- **[`openpawpi-skills`](https://github.com/kevin8864/openpawpi-skills)** (Public): Official community skills registry (`registry.json`), 3-file plugin starter template, and automated CI PR validator.
- **`openpawpi-memory`** (Private) + optional LAN `rsync`: Stores family profiles, `owners.json` permissions, and mathematical face/voiceprint embeddings only (zero raw photos or audio uploaded).

See [CHANGELOG.md](CHANGELOG.md) for full `v0.2.0` release highlights.

## 🚀 Quick Start (Mac / Windows / VSCode — No Robot Required)

```bash
# 1. Run full unit test suite (86 tests, zero external deps required)
python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. Full-sensory simulator (real webcam + mic + neural voice + mocked 4 legs)
export GEMINI_API_KEY="your-key"
python3 -m brain --backend mock --mic --tts --camera

# 3. Offline simulation via local Ollama
OLLAMA_MODEL=qwen3.5:2b python3 -m brain --backend mock --offline --once "Hi PawPi, wave!"
```

## 🧒 Kids & Beginners Guide

Open [`docs/kids_guide.html`](docs/kids_guide.html) in any browser for an interactive, offline-friendly guide designed for young Python beginners using VSCode (with an animated PawPi simulator, mini Python playground, and 4-level roadmap).

## 🤖 Deploy to Raspberry Pi 5 (PuppyPi)

```bash
# From Mac -> Pi5 (add --with-wheels to include offline wheels/pi5)
PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh

# On Pi5: install & run hardware smoke test
ssh ubuntu@puppypi.local "cd ~/openpawpi && ./deploy/install_pi5.sh && python3 deploy/smoke_test_pi5.py --motion-check"
```

### 📶 WiFi Auto-Connect (Home LAN + iPhone Hotspot Backup for School Demos)

Keep WiFi credentials **only on the Pi 5 OS** (never commit them to Git). Configure priority fallback once via `nmcli`:

```bash
# 1. Home WiFi (highest priority — auto-connects at home)
sudo nmcli device wifi connect "YOUR_HOME_WIFI" password "YOUR_HOME_PASSWORD"
sudo nmcli connection modify "YOUR_HOME_WIFI" connection.autoconnect yes connection.autoconnect-priority 100

# 2. Mobile Hotspot Backup (auto-connects at school/demos when away from home)
sudo nmcli device wifi connect "MyHotspot" password "HOTSPOT_PASSWORD"
sudo nmcli connection modify "MyHotspot" connection.autoconnect yes connection.autoconnect-priority 50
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
| **Add / Update Skills (Online via GitHub)** | Browse [openpawpi-skills](https://github.com/kevin8864/openpawpi-skills) & install: `python3 -m skills_loader install https://github.com/<user>/<skill-repo>`<br>Or push to your private `openpawpi-memory` repo and say **"reload skills"** (`puppy_reload(pull_git=true)`) | Instant | Zero-restart hot-reload! Pulls latest skills from GitHub and registers new MCP tools live while the robot stays awake. |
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
