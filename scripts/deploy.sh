#!/bin/bash
# deploy.sh - 一键部署到树莓派
set -e

# ═══════════════════════════════════════════════════════
# 配置区 - 根据你的环境修改
# ═══════════════════════════════════════════════════════
RPI_HOST="${RPI_HOST:-hiwonder@puppypi.local}"
RPI_PATH="${RPI_PATH:-/home/hiwonder/openpawpi}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# ═══════════════════════════════════════════════════════
# 颜色输出
# ═══════════════════════════════════════════════════════
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step() { echo -e "${BLUE}[STEP]${NC} $1"; }

# ═══════════════════════════════════════════════════════
# 解析参数
# ═══════════════════════════════════════════════════════
SKIP_TEST=false
QUICK_SYNC=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-test) SKIP_TEST=true; shift ;;
        --quick) QUICK_SYNC=true; shift ;;
        -h|--help)
            echo "用法: $0 [选项]"
            echo "选项:"
            echo "  --skip-test  跳过本地测试"
            echo "  --quick      快速同步（仅同步代码）"
            echo "  -h, --help   显示帮助"
            exit 0
            ;;
        *) log_error "未知参数: $1"; exit 1 ;;
    esac
done

# ═══════════════════════════════════════════════════════
# 步骤 1: 本地测试
# ═══════════════════════════════════════════════════════
if [ "$SKIP_TEST" = false ] && [ "$QUICK_SYNC" = false ]; then
    log_step "🧪 步骤 1/5: 本地测试..."

    cd "$PROJECT_ROOT"

    # 检查 Python
    if command -v python3 &> /dev/null; then
        log_info "检查代码语法..."
        python3 -m py_compile src/main.py 2>/dev/null || log_warn "语法检查失败"

        # 运行单元测试
        if [ -d "tests" ]; then
            log_info "运行单元测试..."
            python3 -m pytest tests/ -q --tb=short 2>/dev/null || log_warn "部分测试失败"
        fi
    fi
fi

# ═══════════════════════════════════════════════════════
# 步骤 2: 测试连接
# ═══════════════════════════════════════════════════════
log_step "🔌 步骤 2/5: 测试 SSH 连接..."

if ! ssh -o ConnectTimeout=5 -o BatchMode=yes "$RPI_HOST" "echo '连接成功'" &>/dev/null; then
    log_error "无法连接到 $RPI_HOST"
    log_info "请检查："
    log_info "  1. 树莓派是否开机"
    log_info "  2. SSH 是否启用"
    log_info "  3. 网络是否连通"
    log_info "  4. SSH 密钥是否配置"
    log_info ""
    log_info "可以设置环境变量修改目标："
    log_info "  export RPI_HOST=用户名@主机地址"
    exit 1
fi

log_info "SSH 连接成功"

# ═══════════════════════════════════════════════════════
# 步骤 3: 同步代码
# ═══════════════════════════════════════════════════════
log_step "📦 步骤 3/5: 同步代码..."

cd "$PROJECT_ROOT"

# 创建目标目录
ssh "$RPI_HOST" "mkdir -p $RPI_PATH/{data,logs}"

# 同步文件
log_info "同步 src/ ..."
rsync -avz --delete \
    --exclude='*.pyc' \
    --exclude='__pycache__' \
    --exclude='.git' \
    "$PROJECT_ROOT/src/" "$RPI_HOST:$RPI_PATH/src/"

log_info "同步 config/ ..."
rsync -avz "$PROJECT_ROOT/config/" "$RPI_HOST:$RPI_PATH/config/"

log_info "同步 requirements/ ..."
rsync -avz "$PROJECT_ROOT/requirements/" "$RPI_HOST:$RPI_PATH/requirements/"

log_info "同步 scripts/ ..."
rsync -avz "$PROJECT_ROOT/scripts/" "$RPI_HOST:$RPI_PATH/scripts/"

# 同步启动脚本
if [ -f "$PROJECT_ROOT/start.sh" ]; then
    rsync -avz "$PROJECT_ROOT/start.sh" "$RPI_HOST:$RPI_PATH/"
fi

log_info "代码同步完成"

# ═══════════════════════════════════════════════════════
# 步骤 4: 安装依赖（如果不是快速模式）
# ═══════════════════════════════════════════════════════
if [ "$QUICK_SYNC" = false ]; then
    log_step "📥 步骤 4/5: 安装依赖..."

    ssh "$RPI_HOST" << 'ENDSSH'
cd /home/hiwonder/openpawpi

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活并安装依赖
source venv/bin/activate

echo "安装 Python 依赖..."
pip install --upgrade pip -q
pip install -r requirements/base.txt -q

# 运行平台特定安装
if [ -f "scripts/setup_rpi.sh" ]; then
    echo "运行平台特定安装..."
    bash scripts/setup_rpi.sh
fi

echo "依赖安装完成"
ENDSSH
fi

# ═══════════════════════════════════════════════════════
# 步骤 5: 验证部署
# ═══════════════════════════════════════════════════════
log_step "✅ 步骤 5/5: 验证部署..."

ssh "$RPI_HOST" << 'ENDSSH'
cd /home/hiwonder/openpawpi
source venv/bin/activate 2>/dev/null || true

echo "验证 Python 导入..."
python3 -c "
import sys
sys.path.insert(0, '.')
from src.platform import get_platform
p = get_platform()
print(f'平台: {p.name}')
print(f'嵌入式: {p.is_embedded}')
" && echo "✅ 代码验证成功"

echo ""
echo "检查 Ollama..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "✅ Ollama 服务正常"
else
    echo "⚠️  Ollama 服务未运行"
    echo "   启动: ollama serve &"
fi
ENDSSH

# ═══════════════════════════════════════════════════════
# 完成
# ═══════════════════════════════════════════════════════
echo ""
log_info "🎉 部署完成！"
echo ""
echo "快速命令:"
echo "  SSH 连接:   ssh $RPI_HOST"
echo "  启动服务:   ssh $RPI_HOST 'cd $RPI_PATH && source venv/bin/activate && python src/main.py'"
echo "  查看日志:   ssh $RPI_HOST 'tail -f $RPI_PATH/logs/openpawpi.log'"
echo "  快速同步:   $0 --quick"
echo ""
