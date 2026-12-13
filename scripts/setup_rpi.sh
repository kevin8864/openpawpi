#!/bin/bash
# setup_rpi.sh - 树莓派平台特定安装
set -e

echo "🔧 配置树莓派环境..."

# 检测是否在树莓派上
if [ -f /proc/cpuinfo ]; then
    if grep -q "Raspberry Pi" /proc/cpuinfo 2>/dev/null; then
        echo "✅ 检测到树莓派"
    else
        echo "⚠️  可能不是树莓派环境"
    fi
fi

# 安装系统依赖
echo "安装系统依赖..."
sudo apt-get update -qq
sudo apt-get install -y -qq \
    portaudio19-dev \
    ffmpeg \
    espeak \
    libespeak-dev \
    alsa-utils \
    2>/dev/null || echo "部分系统依赖可能已安装"

# 检查 Ollama
echo ""
echo "检查 Ollama..."
if command -v ollama &> /dev/null; then
    echo "✅ Ollama 已安装"

    # 确保服务运行
    if ! pgrep -x "ollama" > /dev/null; then
        echo "启动 Ollama 服务..."
        ollama serve > /dev/null 2>&1 &
        sleep 2
    fi

    # 检查模型
    if ollama list | grep -q "glm-edge"; then
        echo "✅ GLM-Edge 模型已安装"
    else
        echo "⚠️  GLM-Edge 模型未安装"
        echo "   安装: ollama pull glm-edge-4b"
    fi
else
    echo "⚠️  Ollama 未安装"
    echo "   安装: curl -fsSL https://ollama.com/install.sh | sh"
fi

# 设置音频
echo ""
echo "配置音频..."
if [ -d /etc/asound.conf ]; then
    echo "音频配置已存在"
fi

# 创建数据目录
mkdir -p data logs

echo ""
echo "✅ 树莓派环境配置完成"
