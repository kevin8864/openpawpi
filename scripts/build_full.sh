#!/bin/bash
# build_full.sh - 首次安装包（含 Ollama + 模型 + App）
#
# 使用：./scripts/build_full.sh [版本号]
#
# 前提：Mac 上已下载 GLM-Edge 模型
#   ollama pull hf.co/zai-org/glm-edge-4b-chat-gguf

set -e

VERSION=${1:-"0.1.0"}
PACKAGE_NAME="openpawpi-full-${VERSION}"
BUILD_DIR="/tmp/${PACKAGE_NAME}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=========================================="
echo "  OpenPawPi 完整安装包构建"
echo "  版本: ${VERSION}"
echo "=========================================="
echo ""

# 检查模型
echo "[检查] GLM-Edge 模型..."
if ! ollama list 2>/dev/null | grep -q "glm-edge"; then
    echo "正在下载 GLM-Edge 模型..."
    ollama pull hf.co/zai-org/glm-edge-4b-chat-gguf
fi
echo "模型已就绪"

# 清理
rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

# 1. App 代码
echo "[1/5] 复制应用代码..."
mkdir -p "${BUILD_DIR}/app"
cp -r "${PROJECT_ROOT}/src" "${BUILD_DIR}/app/"
cp -r "${PROJECT_ROOT}/config" "${BUILD_DIR}/app/"
cp "${PROJECT_ROOT}/requirements/base.txt" "${BUILD_DIR}/app/requirements.txt"

# 2. Python 依赖
echo "[2/5] 下载 Python 依赖..."
mkdir -p "${BUILD_DIR}/wheels"
pip download -r "${PROJECT_ROOT}/requirements/base.txt" \
    -d "${BUILD_DIR}/wheels" \
    --platform manylinux2014_aarch64 \
    --only-binary=:all: \
    --python-version 311 2>/dev/null || true
pip download -r "${PROJECT_ROOT}/requirements/base.txt" \
    -d "${BUILD_DIR}/wheels" --no-deps 2>/dev/null || true

# 3. Ollama 二进制
echo "[3/5] 下载 Ollama ARM64..."
mkdir -p "${BUILD_DIR}/ollama"
curl -sL -o "${BUILD_DIR}/ollama/ollama" \
    "https://github.com/ollama/ollama/releases/download/v0.5.7/ollama-linux-arm64"
chmod +x "${BUILD_DIR}/ollama/ollama"

# 4. 模型
echo "[4/5] 复制模型（需要几分钟）..."
mkdir -p "${BUILD_DIR}/models"
rsync -a "$HOME/.ollama/models/" "${BUILD_DIR}/models/" 2>/dev/null || \
    cp -r "$HOME/.ollama/models" "${BUILD_DIR}/"

# 5. 安装脚本
echo "[5/5] 创建安装脚本..."
cat > "${BUILD_DIR}/install.sh" << 'EOF'
#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="${HOME}/openpawpi"

echo "=== OpenPawPi 首次安装 ==="

# 系统依赖
echo "[1/4] 系统依赖..."
sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv portaudio19-dev ffmpeg espeak 2>/dev/null || true

# Ollama
echo "[2/4] 安装 Ollama..."
sudo mkdir -p /usr/local/bin /usr/share/ollama
sudo cp "${SCRIPT_DIR}/ollama/ollama" /usr/local/bin/ollama
sudo chmod +x /usr/local/bin/ollama
mkdir -p "$HOME/.ollama"
cp -r "${SCRIPT_DIR}/models" "$HOME/.ollama/"

# 创建 Ollama 服务
sudo tee /etc/systemd/system/ollama.service > /dev/null << SVC
[Unit]
Description=Ollama Service
After=network.target

[Service]
Type=simple
ExecStart=/usr/local/bin/ollama serve
Restart=always

[Install]
WantedBy=multi-user.target
SVC
sudo systemctl daemon-reload
sudo systemctl enable --now ollama
sleep 2

# App
echo "[3/4] 安装应用..."
mkdir -p "${INSTALL_DIR}"
cp -r "${SCRIPT_DIR}/app/"* "${INSTALL_DIR}/"
cd "${INSTALL_DIR}"
python3 -m venv venv && source venv/bin/activate
pip install --no-index --find-links="${SCRIPT_DIR}/wheels" -r requirements.txt 2>/dev/null || pip install -r requirements.txt

# 启动脚本
echo "[4/4] 创建启动脚本..."
cat > "${INSTALL_DIR}/start.sh" << 'START'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
export PYTHONPATH=.
python3 src/main.py
START
chmod +x "${INSTALL_DIR}/start.sh"

echo ""
echo "安装完成！"
echo "启动: ${INSTALL_DIR}/start.sh"
EOF
chmod +x "${BUILD_DIR}/install.sh"

# 打包
echo "打包中..."
cd /tmp
tar czf "${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz" "${PACKAGE_NAME}"
rm -rf "${BUILD_DIR}"

SIZE=$(du -h "${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz" | cut -f1)
echo ""
echo "完成: ${PACKAGE_NAME}.tar.gz (${SIZE})"
echo ""
echo "传输: scp ${PACKAGE_NAME}.tar.gz hiwonder@puppypi.local:~/"
echo "安装: tar xzf ${PACKAGE_NAME}.tar.gz && cd ${PACKAGE_NAME} && ./install.sh"
