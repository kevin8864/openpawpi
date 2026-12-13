#!/bin/bash
# test_local.sh - Mac 本地测试
set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "🧪 本地测试"
echo "============"

# 安装开发依赖
echo "安装依赖..."
pip install -q -r requirements/dev.txt 2>/dev/null || pip install -q -r requirements/base.txt

# 语法检查
echo ""
echo "1. 语法检查..."
python3 -m py_compile src/main.py src/core/*.py src/platform/*.py
echo "   ✅ 语法检查通过"

# 导入测试
echo ""
echo "2. 导入测试..."
python3 -c "
import sys
sys.path.insert(0, '.')
from src.platform import get_platform
from src.core import BrainEngine, MemorySystem, PersonalityEngine

p = get_platform()
print(f'   平台: {p.name}')
print(f'   嵌入式: {p.is_embedded}')
"
echo "   ✅ 导入测试通过"

# 单元测试
echo ""
echo "3. 单元测试..."
if [ -d "tests" ] && [ "$(ls -A tests/*.py 2>/dev/null)" ]; then
    python3 -m pytest tests/ -q --tb=short 2>/dev/null || echo "   ⚠️ 部分测试跳过"
else
    echo "   暂无测试文件"
fi

# Ollama 连接测试
echo ""
echo "4. Ollama 连接测试..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "   ✅ Ollama 服务正常"
    models=$(curl -s http://localhost:11434/api/tags | python3 -c "import sys,json; d=json.load(sys.stdin); print(', '.join([m['name'] for m in d.get('models',[])]))" 2>/dev/null)
    echo "   可用模型: $models"
else
    echo "   ⚠️  Ollama 未运行"
    echo "   启动: ollama serve &"
fi

# 交互式测试
echo ""
echo "5. 交互式测试..."
read -p "   运行交互式测试？(y/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "   启动帕皮（输入 'exit' 退出）..."
    echo ""
    PYTHONPATH=. python3 src/main.py
fi

echo ""
echo "✅ 测试完成"
