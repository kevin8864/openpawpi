#!/bin/bash
# docker.sh - Docker 开发环境管理脚本
set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

IMAGE_NAME="openpawpi-dev"
CONTAINER_NAME="openpawpi-dev"

# 颜色
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_step() { echo -e "${YELLOW}[STEP]${NC} $1"; }

# 命令
case "${1:-help}" in
    build)
        log_step "构建 Docker 镜像..."
        docker build -f Dockerfile.dev -t $IMAGE_NAME .
        log_info "镜像构建完成: $IMAGE_NAME"
        ;;

    run)
        log_step "启动开发容器..."
        docker run -it --rm \
            --name $CONTAINER_NAME \
            --platform linux/arm64 \
            -v "$PROJECT_ROOT:/app" \
            $IMAGE_NAME \
            bash
        ;;

    exec)
        log_step "在运行中的容器执行命令..."
        docker exec -it $CONTAINER_NAME bash
        ;;

    test)
        log_step "在容器内运行测试..."
        docker run -it --rm \
            --platform linux/arm64 \
            -v "$PROJECT_ROOT:/app" \
            $IMAGE_NAME \
            bash -c "cd /app && python -m pytest tests/ -v"
        ;;

    shell)
        log_step "启动交互式 Python shell..."
        docker run -it --rm \
            --platform linux/arm64 \
            -v "$PROJECT_ROOT:/app" \
            $IMAGE_NAME \
            python3
        ;;

    clean)
        log_step "清理 Docker 资源..."
        docker container prune -f
        docker image prune -f
        log_info "清理完成"
        ;;

    *)
        echo "OpenPawPi Docker 管理脚本"
        echo ""
        echo "用法: $0 <命令>"
        echo ""
        echo "命令:"
        echo "  build   构建 Docker 镜像"
        echo "  run     启动交互式容器"
        echo "  test    在容器内运行测试"
        echo "  shell   启动 Python 交互式环境"
        echo "  clean   清理 Docker 资源"
        echo ""
        echo "示例:"
        echo "  $0 build          # 构建镜像"
        echo "  $0 run            # 进入容器"
        echo "  $0 test           # 运行测试"
        ;;
esac
