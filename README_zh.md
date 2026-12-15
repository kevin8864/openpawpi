<p align="center">
  <img src="docs/assets/openpawpi_youtube_banner.png" alt="OpenPawPi — Embodied AI · Robotics · AR Arena" width="100%" />
</p>

# 🐕 OpenPawPi

[English](README.md) | **中文**

**OpenPawPi（帕皮 / PawPi）** 是一个面向 **$400–$500 级桌面机器人** 的开源**端侧优先（Edge-First）具身智能操作系统**——首发深度实测 **Hiwonder PuppyPi（树莓派 5）**，并通过极薄的硬件适配层解耦，未来可平滑扩展到 **Microduck（Open Duck Mini）** 等任意 Linux/树莓派桌面陪伴机器人。

它把零散的 ROS 单项脚本升级为一个**开机即活、具备生物生命感、近乎 0 API 消耗、隐私本地化、且适合家长和孩子共同开发**的家庭具身 AI 伙伴。

## ⚡ 端侧优先混合架构（极低 API 消耗，家用近乎 0 成本）

市面上许多纯云端 AI 机器人全天候把音视频推上云端，动辄每月消耗 $50~$100 Token 费且延迟高。**OpenPawPi 将 90%+ 高频交互全部压在树莓派 5 本地跑**：

| 能力模块 | 运行位置 | 延迟 / 费用 |
|---|---|---|
| **中英离线语音识别**（`sherpa-onnx` SenseVoice INT8） | 🟢 **100% 树莓派本地** | ~100–400ms · **0 元** |
| **高频动作指令**（站/坐/走/转/握手/休息） | 🟢 **100% 本地极速路由** | `<1ms` · **0 元** |
| **三态生命感引擎**（打盹省电/清醒张望/超声波摸头 + IMU 防摔） | 🟢 **100% 树莓派本地** | 实时 · **0 元** |
| **人脸记忆 + 声纹辨人 + AR 玩具识别** | 🟢 **100% 树莓派本地** | 本地 ONNX/OpenCV · **0 元** |
| **0ms 常用语缓存 + 离线 Kokoro v1.1-zh 双语语音** | 🟢 **100% 树莓派本地** | 0ms / 本地 · **0 元** |
| **手机极简文字聊天页（`:8090`）** | 🟢 **100% 本地 / Tailscale** | 0 额外 Token · **0 元** |
| **自由闲聊 & 复杂看图问答（`puppy_see`）** | ☁️ **按需调用云端大模型**（Gemini Flash / DeepSeek / Qwen 等）→ **断网无缝切本地 Ollama** | 免费层基本 0 元 |

## ✨ 核心架构与亮点

- **通用大脑层（85% 硬件无关，`brain/`、`autonomy/`、`vision/`、`audio/`）**：离线 0.5s 语音、人脸/声纹家庭记忆、三态生命感引擎、全局防撞锁与单声道语音队列、手机 PWA 文字遥控页、热加载技能插件——**换 Microduck（Open Duck Mini）等新机身可直接复用**。
- **薄硬件适配层（15% 机身专属，`mcp_server/backends/`）**：标准 JSON-RPC 2.0 MCP Stdio（20+ 工具），真机对齐幻尔原厂 `/puppy_control/velocity/autogait` 与姿态安全包络，电脑上 `--backend mock` 零硬件即可全感官开发。
- **三仓开源生态**：
  - `openpawpi`（核心 OS 仓，110 项单元测试 + 6 国语言互动文档 + 官方案例技能）
  - [`openpawpi-skills`](https://github.com/openpawpi/openpawpi-skills)（社区技能与 Sim-to-Real RL 步态包注册中心 + 3 文件模板 + CI 自动校验）
  - `openpawpi-memory`（家庭私有记忆仓，只同步数学特征向量，绝不上传原图和录音）

完整更新日志见 [CHANGELOG.md](CHANGELOG.md)。

## 📖 6 国语言互动文档（在线 GitHub Pages）

直接访问在线站点 **[https://openpawpi.github.io/openpawpi/](https://openpawpi.github.io/openpawpi/)**（支持 中 / En / 日 / Es / De / Fr 一键切换）：
- **整体架构设计图解**：[`docs/architecture.html`](docs/architecture.html)
- **少儿 VSCode + Python 互动手册**：[`docs/kids_guide.html`](docs/kids_guide.html)
- **10–16 岁 AI 进阶开发指南**：[`docs/advanced_ai_guide.html`](docs/advanced_ai_guide.html)

## 🚀 快速开始（Mac / Windows / VSCode，无需真机）

```bash
# 1. 运行全量 110 项单元测试（纯 Python 3.11+ 标准库，零外部依赖）
python3 -m unittest discover -s tests -p "test_*.py" -v

# 2. 全感官仿真模式（真摄像头 + 真麦克风 + 真人语音 + 模拟四条腿）
export GEMINI_API_KEY="你的_GEMINI_API_KEY"
python3 -m brain --backend mock --mic --tts --camera

# 3. 离线模拟模式（连接本地 Ollama）
OLLAMA_MODEL=qwen3.5:2b python3 -m brain --backend mock --offline --once "你好帕皮，挥挥手吧！"
```

## 🌐 多厂商云端大模型一键切换 + 本地 Ollama 热备

支持通过环境变量 `OPENPAWPI_LLM_PROVIDER` 自由切换大模型，不同地区和偏好的玩家只需填自己的 Key 即可使用（云端异常或断网时自动无缝回退到本地预热常驻的 Ollama `qwen3.5:2b`）：

| `OPENPAWPI_LLM_PROVIDER` | 默认模型 | API Key 环境变量 | 单次语音直连 | 适用场景 |
|---|---|---|---|---|
| `gemini` *(默认)* | `gemini-3.5-flash-lite` | `GEMINI_API_KEY` | ✅ 支持 | 免费额度大、极速、自动发现最新 Flash 模型 |
| `openai` | `gpt-4o-mini` | `OPENAI_API_KEY` | — | 标准 OpenAI 接口 |
| `deepseek` | `deepseek-chat` | `DEEPSEEK_API_KEY` | — | 中国大陆直连免梯子、中文极强 |
| `qwen` | `qwen-turbo` | `DASHSCOPE_API_KEY` | — | 阿里云通义千问，国内直连极快 |
| `openrouter` | `google/gemini-2.5-flash` | `OPENROUTER_API_KEY` | — | 一个 Key 切换上百个模型 |
| `groq` | `llama-3.3-70b-versatile` | `GROQ_API_KEY` | — | 超低延迟推理 |
| `ollama` | `qwen3.5:2b` | *(无需 Key)* | — | 100% 离线本地运行（开机自动预热进内存） |

```bash
# 示例：切换到 DeepSeek
export OPENPAWPI_LLM_PROVIDER=deepseek
export DEEPSEEK_API_KEY="你的Key"
python3 -m brain --tts
```
*(也支持 `OPENPAWPI_CLOUD_URL` / `OPENPAWPI_CLOUD_API_KEY` / `OPENPAWPI_CLOUD_MODEL` 接入任何自定义 OpenAI 兼容接口。)*

## 🤖 部署到树莓派 5（PuppyPi）

```bash
PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh --with-wheels
ssh ubuntu@puppypi.local "cd ~/openpawpi && ./deploy/install_pi5.sh --offline && python3 deploy/smoke_test_pi5.py --motion-check"
```

### 📶 开机自动连网（家里 WiFi 主力 + iPhone 热点外出演示备胎）

WiFi 密码只保存在树莓派本地系统，**绝不提交到 Git**：

1. **第 1 步：首次连家里 WiFi（纯手机点点点，无需 `sudo` 和命令行）**
   - 机器狗出厂默认是 AP 热点直连模式（`HW-xxxxxx`，无外网）。
   - 打开手机 **WonderPi APP** → 选 PuppyPi → 点右下角 **`+`** → **「局域网模式」** → 输入家里 WiFi 密码配网一次即可。此后每次重启都会自动记住并连上家网（Mac 直接用 `pi@raspberrypi.local` 连接）。
2. **第 2 步：可选——添加手机热点作为出门备用网（在树莓派上通过 `nmcli` 添加，不中断当前连接；修改系统网络配置需 `sudo`）**：

```bash
# 提高家里 WiFi 优先级(10)，并添加手机热点备胎(优先级 5)
sudo nmcli con modify "家里WiFi名称" connection.autoconnect yes connection.autoconnect-priority 10
sudo nmcli con add type wifi ifname wlan0 con-name "MyHotspot" ssid "MyHotspot" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "热点密码" \
  connection.autoconnect yes connection.autoconnect-priority 5
```

> **树莓派 5 连接 iPhone 热点避坑 3 要点**：
> 1. 打开 iPhone **设置 → 个人热点 → 最大兼容性**（强制 2.4GHz WPA2）。
> 2. 热点名称改为**纯英文、无空格、无弯撇号**（避开默认 `XXX’s iPhone`，改如 `MyHotspot`）。
> 3. 机器狗开机时，让 iPhone 停留在「个人热点」页面约 15 秒等待连上即可。
> 4. 即使现场彻底断网，OpenPawPi 也会自动降级为本地 Ollama + 本地人脸库 + 本地技能插件正常运行。

## 🔄 第一次部署 vs. 日常更新 & 如何新增小技能

| 场景 | 执行方式 | 耗时 | 说明 |
|---|---|---|---|
| **第 1 次（刚拆箱部署）** | `PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh`（无网加 `--with-wheels`） | 约 1 分钟 | 首次同步代码、在树莓派原生创建 `.venv` 装齐依赖并配置 `systemd` 开机自启（真机不套 Docker，避免舵机/音频/ROS 2 穿透损耗）。 |
| **以后每次（更新核心代码）** | `PI_HOST=ubuntu@puppypi.local ./deploy/deploy_to_pi5.sh` | 约 2 秒 | `rsync` 增量同步改动文件，**不会重装已有依赖**。 |
| **新增/升级小技能（联网自动拉 GitHub）** | 在官方技能索引仓 [openpawpi-skills](https://github.com/openpawpi/openpawpi-skills) 浏览并安装：`python3 -m skills_loader install https://github.com/<user>/<skill-repo>`<br>或推送到你的私有记忆仓后，直接对机器狗说 **「重新加载技能」**（触发 `puppy_reload(pull_git=true)`） | 秒级 | **零重启热加载！** 机器狗自动从 GitHub `git pull` 拉取最新技能并立刻上线，无需重启。 |
| **新增小技能（离线/学校展示现场）** | `python3 -m skills_loader install ./my-local-skill`，然后说 **「重新加载技能」**（`pull_git=false`） | 秒级 | 完全不需要外网，直接加载本地技能目录并热生效。 |
| **电脑全感官仿真开发** | `python3 -m brain --backend mock --mic --tts --camera` | 秒级 | 在 Mac/Windows 上用**真摄像头 + 真麦克风 + 真人语音 + 模拟四条腿**完整调试，满意后再同步上狗。 |

## 📄 开源与商业授权协议

**采用双许可模式：AGPL-3.0 + 商业/教育机构授权**

- **个人/爱好者使用**：遵循 [GNU AGPL-3.0](LICENSE)，完全免费。
- **学校、教育培训机构及商业使用**：若用于机构教学、商业硬件打包或闭源衍生产品，需获取商业授权 — 详见 [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md)。
