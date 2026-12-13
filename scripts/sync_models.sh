#!/bin/bash
# sync_models.sh - 模型同步工具
#
# 用途：在 Mac 下载模型，同步到树莓派
#
# 使用：
#   ./scripts/sync_models.sh pull <模型名>     # Mac 上下载模型
#   ./scripts/sync_models.sh pack              # 打包所有模型
#   ./scripts/sync_models.sh push              # 同步到树莓派
#   ./scripts/sync_models.sh list              # 列出已下载模型

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODELS_DIR="$HOME/.ollama/models"
PACKAGE_NAME="ollama-models.tar.gz"

case "${1:-help}" in
    pull)
        MODEL=${2:-"hf.co/zai-org/glm-edge-4b-chat-gguf"}
        echo "下载模型: ${MODEL}"
        ollama pull "${MODEL}"
        echo "完成！"
        ;;

    list)
        echo "已下载的模型："
        ollama list
        echo ""
        echo "模型文件位置: ${MODELS_DIR}"
        du -sh "${MODELS_DIR}" 2>/dev/null || echo "目录不存在"
        ;;

    pack)
        echo "打包模型..."
        if [ ! -d "${MODELS_DIR}" ]; then
            echo "错误: 模型目录不存在"
            exit 1
        fi
        cd "$HOME/.ollama"
        tar czf "${PROJECT_ROOT}/${PACKAGE_NAME}" models/
        SIZE=$(du -h "${PROJECT_ROOT}/${PACKAGE_NAME}" | cut -f1)
        echo "完成: ${PACKAGE_NAME} (${SIZE})"
        ;;

    push)
        HOST=${2:-"hiwonder@puppypi.local"}
        echo "同步模型到 ${HOST}..."

        # 方法1：直接 rsync（推荐，增量同步）
        echo "使用 rsync 增量同步..."
        rsync -avz --progress "${MODELS_DIR}/" "${HOST}:~/.ollama/models/"

        echo ""
        echo "完成！在树莓派上运行以下命令验证："
        echo "  ssh ${HOST} 'ollama list'"
        ;;

    push-pack)
        # 方法2：打包传输（适合首次同步大量模型）
        HOST=${2:-"hiwonder@puppypi.local"}
        echo "打包并传输到 ${HOST}..."

        # 打包
        cd "$HOME/.ollama"
        tar czf "${PROJECT_ROOT}/${PACKAGE_NAME}" models/

        # 传输
        scp "${PROJECT_ROOT}/${PACKAGE_NAME}" "${HOST}:~/"

        # 在树莓派上解压
        echo "在树莓派上解压..."
        ssh "${HOST}" "cd ~/.ollama && tar xzf ~/${PACKAGE_NAME}"

        echo "完成！"
        ;;

    add-to-package)
        # 将模型添加到离线安装包
        VERSION=${2:-"0.1.0"}
        echo "更新离线安装包中的模型..."

        BUILD_DIR="/tmp/openpawpi-full-${VERSION}"

        if [ ! -d "${BUILD_DIR}" ]; then
            echo "错误: 请先运行 build_full.sh 构建安装包"
            exit 1
        fi

        echo "复制模型..."
        rm -rf "${BUILD_DIR}/models"
        cp -r "${MODELS_DIR}" "${BUILD_DIR}/"

        echo "重新打包..."
        cd /tmp
        tar czf "${PROJECT_ROOT}/openpawpi-full-${VERSION}.tar.gz" "openpawpi-full-${VERSION}"

        SIZE=$(du -h "${PROJECT_ROOT}/openpawpi-full-${VERSION}.tar.gz" | cut -f1)
        echo "完成: openpawpi-full-${VERSION}.tar.gz (${SIZE})"
        ;;

    *)
        echo "模型同步工具"
        echo ""
        echo "用法: $0 <命令> [参数]"
        echo ""
        echo "命令："
        echo "  pull <模型>       下载模型到 Mac"
        echo "                    示例: $0 pull hf.co/zai-org/glm-edge-4b-chat-gguf"
        echo ""
        echo "  list              列出已下载的模型"
        echo ""
        echo "  pack              打包所有模型"
        echo ""
        echo "  push [主机]       增量同步到树莓派（推荐）"
        echo "                    示例: $0 push hiwonder@puppypi.local"
        echo ""
        echo "  push-pack [主机]  打包后传输（适合首次同步）"
        echo ""
        echo "  add-to-package    更新离线安装包中的模型"
        echo ""
        echo "常用模型："
        echo "  hf.co/zai-org/glm-edge-4b-chat-gguf   GLM-Edge 4B (推荐)"
        echo "  hf.co/zai-org/glm-edge-1.5b-chat-gguf GLM-Edge 1.5B (更快)"
        ;;
esac
