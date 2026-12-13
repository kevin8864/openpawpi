#!/bin/bash
# start.sh - 启动 OpenPawPi
cd "$(dirname "$0")"

# 激活虚拟环境（如果存在）
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# 设置 Python 路径
export PYTHONPATH=.

# 启动
python3 src/main.py
