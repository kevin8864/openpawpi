#!/bin/bash
# build_update.sh - 更新包（仅 App，用于已安装的系统）
#
# 使用：./scripts/build_update.sh [版本号]

set -e

VERSION=${1:-"0.1.0"}
PACKAGE_NAME="openpawpi-update-${VERSION}"
BUILD_DIR="/tmp/${PACKAGE_NAME}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=========================================="
echo "  OpenPawPi 更新包构建"
echo "  版本: ${VERSION}"
echo "=========================================="

# 清理
rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

# 1. App 代码
echo "[1/2] 复制应用代码..."
cp -r "${PROJECT_ROOT}/src" "${BUILD_DIR}/"
cp -r "${PROJECT_ROOT}/config" "${BUILD_DIR}/"
cp "${PROJECT_ROOT}/requirements/base.txt" "${BUILD_DIR}/requirements.txt"

# 2. 更新脚本
echo "[2/2] 创建更新脚本..."
cat > "${BUILD_DIR}/update.sh" << 'EOF'
#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="${HOME}/openpawpi"

echo "=== OpenPawPi 更新 ==="

# 备份
if [ -d "${INSTALL_DIR}" ]; then
    echo "备份旧版本..."
    mv "${INSTALL_DIR}" "${INSTALL_DIR}.bak.$(date +%Y%m%d%H%M%S)"
fi

# 复制新代码
echo "更新代码..."
mkdir -p "${INSTALL_DIR}"
cp -r "${SCRIPT_DIR}/src" "${INSTALL_DIR}/"
cp -r "${SCRIPT_DIR}/config" "${INSTALL_DIR}/"
cp "${SCRIPT_DIR}/requirements.txt" "${INSTALL_DIR}/"

# 更新依赖
cd "${INSTALL_DIR}"
if [ -d "venv" ]; then
    source venv/bin/activate
    pip install -r requirements.txt --quiet
else
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
fi

# 启动脚本
cat > "${INSTALL_DIR}/start.sh" << 'START'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
export PYTHONPATH=.
python3 src/main.py
START
chmod +x "${INSTALL_DIR}/start.sh"

echo ""
echo "更新完成！"
echo "启动: ${INSTALL_DIR}/start.sh"

# 重启服务（如果存在）
if sudo systemctl is-active openpawpi &>/dev/null; then
    echo "重启服务..."
    sudo systemctl restart openpawpi
fi
EOF
chmod +x "${BUILD_DIR}/update.sh"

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
echo "更新: tar xzf ${PACKAGE_NAME}.tar.gz && cd ${PACKAGE_NAME} && ./update.sh"
