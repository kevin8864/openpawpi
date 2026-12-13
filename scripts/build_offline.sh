#!/bin/bash
# build_offline.sh - 完全离线安装包（含 Ollama + 模型）
#
# 前提条件：
#   1. Mac 上已安装 Ollama 并下载了 glm-edge-4b 模型
#      ollama pull glm-edge-4b
#
# 使用：
#   ./scripts/build_offline.sh

set -e

VERSION=${1:-"0.1.0"}
PACKAGE_NAME="openpawpi-offline-${VERSION}"
BUILD_DIR="/tmp/${PACKAGE_NAME}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=========================================="
echo "  OpenPawPi 完全离线安装包构建工具"
echo "  版本: ${VERSION}"
echo "=========================================="
echo ""

# 检查模型是否存在
echo "[检查] 检查 GLM-Edge 模型..."
if [ ! -d "$HOME/.ollama/models" ]; then
    echo "错误: 未找到 Ollama 模型目录"
    echo ""
    echo "请先下载模型："
    echo "  ollama pull glm-edge-4b"
    echo ""
    exit 1
fi

# 检查模型文件
MODEL_SIZE=$(du -sh "$HOME/.ollama/models" 2>/dev/null | cut -f1)
echo "找到模型目录: $HOME/.ollama/models (${MODEL_SIZE})"

# 清理旧构建
rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

# ═══════════════════════════════════════════
# 1. 复制应用代码
# ═══════════════════════════════════════════
echo ""
echo "[1/6] 复制应用代码..."
mkdir -p "${BUILD_DIR}/app/src" "${BUILD_DIR}/app/config"
cp -r "${PROJECT_ROOT}/src/"* "${BUILD_DIR}/app/src/"
cp -r "${PROJECT_ROOT}/config/"* "${BUILD_DIR}/app/config/"
cp "${PROJECT_ROOT}/requirements/base.txt" "${BUILD_DIR}/app/requirements.txt"

# ═══════════════════════════════════════════
# 2. 下载 Python 依赖（ARM64）
# ═══════════════════════════════════════════
echo "[2/6] 下载 Python 依赖（ARM64）..."
mkdir -p "${BUILD_DIR}/wheels"
pip download \
    -r "${PROJECT_ROOT}/requirements/base.txt" \
    -d "${BUILD_DIR}/wheels" \
    --platform manylinux2014_aarch64 \
    --only-binary=:all: \
    --python-version 311 \
    2>/dev/null || echo "部分包可能需要源码"

# 补充：下载通用包（无平台限制的纯 Python 包）
pip download \
    -r "${PROJECT_ROOT}/requirements/base.txt" \
    -d "${BUILD_DIR}/wheels" \
    --no-deps \
    2>/dev/null || true

WHEELS_COUNT=$(ls "${BUILD_DIR}/wheels"/*.whl 2>/dev/null | wc -l)
echo "已下载 ${WHEELS_COUNT} 个 wheel 包"

# ═══════════════════════════════════════════
# 3. 下载 Ollama ARM64 二进制
# ═══════════════════════════════════════════
echo "[3/6] 下载 Ollama ARM64..."
OLLAMA_VERSION="0.5.7"
OLLAMA_URL="https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-arm64"

mkdir -p "${BUILD_DIR}/ollama"
if [ ! -f "${BUILD_DIR}/ollama/ollama" ]; then
    curl -L -o "${BUILD_DIR}/ollama/ollama" "${OLLAMA_URL}"
    chmod +x "${BUILD_DIR}/ollama/ollama"
    echo "Ollama ${OLLAMA_VERSION} 下载完成"
else
    echo "Ollama 已存在"
fi

# ═══════════════════════════════════════════
# 4. 复制 GLM-Edge 模型
# ═══════════════════════════════════════════
echo "[4/6] 复制 GLM-Edge 模型（这可能需要几分钟）..."
mkdir -p "${BUILD_DIR}/models"
rsync -a --info=progress2 "$HOME/.ollama/models/" "${BUILD_DIR}/models/"
echo "模型复制完成"

# ═══════════════════════════════════════════
# 5. 创建离线安装脚本
# ═══════════════════════════════════════════
echo "[5/6] 创建离线安装脚本..."
cat > "${BUILD_DIR}/install.sh" << 'INSTALL_SCRIPT'
#!/bin/bash
# OpenPawPi 离线安装脚本（完全离线，无需网络）

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="${HOME}/openpawpi"

echo "=========================================="
echo "  OpenPawPi 离线安装程序"
echo "=========================================="
echo ""

# 检查架构
ARCH=$(uname -m)
if [[ "$ARCH" != "aarch64" && "$ARCH" != "arm64" ]]; then
    echo "错误: 当前架构是 $ARCH，此安装包仅支持 ARM64"
    exit 1
fi

# ─────────────────────────────────────────
# 1. 安装系统依赖（需要网络，但失败不影响核心功能）
# ─────────────────────────────────────────
echo "[1/4] 安装系统依赖..."
sudo apt-get update 2>/dev/null || true
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    portaudio19-dev ffmpeg espeak \
    2>/dev/null || echo "警告: 部分系统依赖安装失败，某些功能可能不可用"

# ─────────────────────────────────────────
# 2. 安装 Ollama（离线）
# ─────────────────────────────────────────
echo ""
echo "[2/4] 安装 Ollama（离线）..."

# 创建 Ollama 目录
sudo mkdir -p /usr/local/bin
sudo mkdir -p /usr/share/ollama

# 复制二进制
sudo cp "${SCRIPT_DIR}/ollama/ollama" /usr/local/bin/ollama
sudo chmod +x /usr/local/bin/ollama

# 复制模型
echo "复制模型文件（这可能需要几分钟）..."
mkdir -p "$HOME/.ollama"
cp -r "${SCRIPT_DIR}/models" "$HOME/.ollama/"

# 创建 ollama 用户和服务（可选）
if ! id ollama &>/dev/null; then
    sudo useradd -r -s /bin/false -m -d /usr/share/ollama ollama 2>/dev/null || true
fi

# 创建 systemd 服务
cat << 'OLLAMA_SERVICE' | sudo tee /etc/systemd/system/ollama.service
[Unit]
Description=Ollama Service
After=network.target

[Service]
Type=simple
User=ollama
Group=ollama
ExecStart=/usr/local/bin/ollama serve
Restart=always
RestartSec=3
Environment="PATH=/usr/local/bin:/usr/bin:/bin"

[Install]
WantedBy=multi-user.target
OLLAMA_SERVICE

sudo systemctl daemon-reload
sudo systemctl enable ollama
sudo systemctl start ollama

echo "等待 Ollama 启动..."
sleep 3

# 验证
if ollama list 2>/dev/null | grep -q "glm-edge"; then
    echo "Ollama 安装成功，模型已就绪"
else
    echo "警告: 模型可能需要重新加载"
fi

# ─────────────────────────────────────────
# 3. 安装应用（离线）
# ─────────────────────────────────────────
echo ""
echo "[3/4] 安装 OpenPawPi 应用..."
mkdir -p "${INSTALL_DIR}"

# 复制代码
cp -r "${SCRIPT_DIR}/app/"* "${INSTALL_DIR}/"

# 创建虚拟环境
cd "${INSTALL_DIR}"
python3 -m venv venv
source venv/bin/activate

# 离线安装依赖
echo "离线安装 Python 依赖..."
pip install --no-index --find-links="${SCRIPT_DIR}/wheels" -r requirements.txt 2>/dev/null || \
pip install -r requirements.txt

# ─────────────────────────────────────────
# 4. 创建启动脚本和服务
# ─────────────────────────────────────────
echo ""
echo "[4/4] 创建启动脚本..."

cat > "${INSTALL_DIR}/start.sh" << 'START_SCRIPT'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
export PYTHONPATH=.
export OLLAMA_URL=http://localhost:11434
python3 src/main.py
START_SCRIPT
chmod +x "${INSTALL_DIR}/start.sh"

# 创建 systemd 服务
cat << 'APP_SERVICE' | sudo tee /etc/systemd/system/openpawpi.service
[Unit]
Description=OpenPawPi Robot Dog
After=network.target ollama.service
Requires=ollama.service

[Service]
Type=simple
User=${USER}
WorkingDirectory=${INSTALL_DIR}
Environment="OLLAMA_URL=http://localhost:11434"
ExecStart=${INSTALL_DIR}/start.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
APP_SERVICE

sudo systemctl daemon-reload
sudo systemctl enable openpawpi

echo ""
echo "=========================================="
echo "  安装完成！"
echo "=========================================="
echo ""
echo "快速启动:"
echo "  ${INSTALL_DIR}/start.sh"
echo ""
echo "或使用服务:"
echo "  sudo systemctl start openpawpi"
echo "  sudo systemctl status openpawpi"
echo ""
echo "查看日志:"
echo "  journalctl -u openpawpi -f"
echo ""
INSTALL_SCRIPT
chmod +x "${BUILD_DIR}/install.sh"

# ═══════════════════════════════════════════
# 6. 打包
# ═══════════════════════════════════════════
echo ""
echo "[6/6] 打包..."
cd /tmp

# 使用 tar 打包（显示进度）
tar cf - "${PACKAGE_NAME}" | pv -s $(du -sb "${PACKAGE_NAME}" | cut -f1) | gzip > "${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz"

# 清理
rm -rf "${BUILD_DIR}"

# 显示结果
FINAL_SIZE=$(du -h "${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz" | cut -f1)
echo ""
echo "=========================================="
echo "  打包完成！"
echo "=========================================="
echo ""
echo "文件: ${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz"
echo "大小: ${FINAL_SIZE}"
echo ""
echo "传输到树莓派:"
echo "  scp ${PACKAGE_NAME}.tar.gz hiwonder@puppypi.local:~/"
echo ""
echo "树莓派上安装（完全离线）:"
echo "  tar xzf ${PACKAGE_NAME}.tar.gz"
echo "  cd ${PACKAGE_NAME}"
echo "  ./install.sh"
echo ""
