#!/bin/bash
# build_package.sh - 打包 OpenPawPi 离线安装包
# 在 Mac 上运行，生成树莓派可用的安装包

set -e

VERSION=${1:-"0.1.0"}
PACKAGE_NAME="openpawpi-${VERSION}"
BUILD_DIR="/tmp/${PACKAGE_NAME}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "======================================"
echo "  OpenPawPi 离线安装包构建工具"
echo "  版本: ${VERSION}"
echo "======================================"

# 清理旧构建
rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

# 1. 复制代码
echo "[1/5] 复制代码..."
mkdir -p "${BUILD_DIR}/app"
cp -r "${PROJECT_ROOT}/src" "${BUILD_DIR}/app/"
cp -r "${PROJECT_ROOT}/config" "${BUILD_DIR}/app/"
cp "${PROJECT_ROOT}/requirements/rpi.txt" "${BUILD_DIR}/app/requirements.txt"

# 2. 下载 Python 依赖（ARM64 whl 文件）
echo "[2/5] 下载 Python 依赖（ARM64）..."
mkdir -p "${BUILD_DIR}/wheels"
pip download \
    -r "${PROJECT_ROOT}/requirements/base.txt" \
    -d "${BUILD_DIR}/wheels" \
    --platform linux/aarch64 \
    --only-binary=:all: \
    --python-version 311 \
    2>/dev/null || echo "部分依赖需要源码编译"

# 3. 复制 Ollama 安装脚本
echo "[3/5] 准备 Ollama 安装..."
cat > "${BUILD_DIR}/install_ollama.sh" << 'OLLAMA_SCRIPT'
#!/bin/bash
# 树莓派上安装 Ollama

if command -v ollama &> /dev/null; then
    echo "Ollama 已安装"
else
    echo "安装 Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
fi

echo "拉取 GLM-Edge 模型..."
ollama pull glm-edge-4b

echo "Ollama 安装完成！"
OLLAMA_SCRIPT
chmod +x "${BUILD_DIR}/install_ollama.sh"

# 4. 创建安装脚本
echo "[4/5] 创建安装脚本..."
cat > "${BUILD_DIR}/install.sh" << 'INSTALL_SCRIPT'
#!/bin/bash
# OpenPawPi 一键安装脚本（树莓派）

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "======================================"
echo "  OpenPawPi 安装程序"
echo "======================================"

# 检查架构
ARCH=$(uname -m)
if [[ "$ARCH" != "aarch64" && "$ARCH" != "arm64" ]]; then
    echo "警告: 当前架构是 $ARCH，建议在 ARM64 设备上运行"
fi

# 1. 安装系统依赖
echo "[1/4] 安装系统依赖..."
sudo apt-get update
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    portaudio19-dev ffmpeg espeak \
    curl \
    || echo "部分依赖可能已安装"

# 2. 安装 Ollama（可选）
echo ""
read -p "是否安装 Ollama + GLM-Edge? (需要网络，约 2.5GB) [y/N]: " install_ollama
if [[ "$install_ollama" =~ ^[Yy]$ ]]; then
    bash "${SCRIPT_DIR}/install_ollama.sh"
else
    echo "跳过 Ollama 安装。稍后可运行: bash ${SCRIPT_DIR}/install_ollama.sh"
fi

# 3. 安装应用
echo "[2/4] 安装 OpenPawPi 应用..."
INSTALL_DIR="${HOME}/openpawpi"
mkdir -p "${INSTALL_DIR}"

# 复制代码
cp -r "${SCRIPT_DIR}/app/"* "${INSTALL_DIR}/"

# 创建虚拟环境
cd "${INSTALL_DIR}"
python3 -m venv venv
source venv/bin/activate

# 安装 Python 依赖
if [ -d "${SCRIPT_DIR}/wheels" ] && [ "$(ls -A ${SCRIPT_DIR}/wheels 2>/dev/null)" ]; then
    echo "从离线包安装依赖..."
    pip install --no-index --find-links="${SCRIPT_DIR}/wheels" -r requirements.txt
else
    echo "从网络安装依赖..."
    pip install -r requirements.txt
fi

# 4. 创建启动脚本
echo "[3/4] 创建启动脚本..."
cat > "${INSTALL_DIR}/start.sh" << 'START_SCRIPT'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
export PYTHONPATH=.
python3 src/main.py
START_SCRIPT
chmod +x "${INSTALL_DIR}/start.sh"

# 5. 创建 systemd 服务（可选）
echo "[4/4] 创建系统服务（可选）..."
read -p "是否创建开机自启服务? [y/N]: " create_service
if [[ "$create_service" =~ ^[Yy]$ ]]; then
    cat > /tmp/openpawpi.service << SERVICE_FILE
[Unit]
Description=OpenPawPi Robot Dog
After=network.target ollama.service

[Service]
Type=simple
User=${USER}
WorkingDirectory=${INSTALL_DIR}
ExecStart=${INSTALL_DIR}/start.sh
Restart=on-failure

[Install]
WantedBy=multi-user.target
SERVICE_FILE
    sudo mv /tmp/openpawpi.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable openpawpi
    echo "服务已创建。启动: sudo systemctl start openpawpi"
fi

echo ""
echo "======================================"
echo "  安装完成！"
echo "======================================"
echo ""
echo "快速启动:"
echo "  cd ${INSTALL_DIR}"
echo "  ./start.sh"
echo ""
echo "或使用服务:"
echo "  sudo systemctl start openpawpi"
echo ""
INSTALL_SCRIPT
chmod +x "${BUILD_DIR}/install.sh"

# 5. 打包
echo "[5/5] 打包..."
cd /tmp
tar czf "${PACKAGE_NAME}.tar.gz" "${PACKAGE_NAME}"
mv "${PACKAGE_NAME}.tar.gz" "${PROJECT_ROOT}/"

# 清理
rm -rf "${BUILD_DIR}"

SIZE=$(du -h "${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz" | cut -f1)
echo ""
echo "======================================"
echo "  打包完成！"
echo "======================================"
echo ""
echo "文件: ${PROJECT_ROOT}/${PACKAGE_NAME}.tar.gz"
echo "大小: ${SIZE}"
echo ""
echo "传输到树莓派:"
echo "  scp ${PACKAGE_NAME}.tar.gz hiwonder@puppypi.local:~/"
echo ""
echo "树莓派上安装:"
echo "  tar xzf ${PACKAGE_NAME}.tar.gz"
echo "  cd ${PACKAGE_NAME}"
echo "  ./install.sh"
echo ""
