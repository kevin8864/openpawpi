# Dockerfile.rpi - 模拟树莓派 ARM64 环境
FROM --platform=linux/arm64 python:3.11-slim-bookworm

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    portaudio19-dev \
    ffmpeg \
    espeak \
    libespeak-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements/base.txt ./requirements.txt

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY src/ ./src/
COPY config/ ./config/

# 创建数据目录
RUN mkdir -p data logs

# 默认命令
CMD ["python", "src/main.py"]
