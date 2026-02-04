#!/usr/bin/env bash
# 快速更新脚本 - 用于代码更新后重新部署

set -euo pipefail

echo "🔄 开始更新服务..."

# 拉取最新代码
echo "📥 [1/4] 拉取最新代码..."
git pull

# 停止旧容器
echo "🛑 [2/4] 停止旧容器..."
sudo docker compose down

# 重新构建和启动
echo "🔨 [3/4] 重新构建镜像..."
sudo docker compose build --no-cache

echo "🚀 [4/4] 启动新容器..."
sudo docker compose up -d

# 显示状态
echo ""
echo "✅ 更新完成！"
echo ""
sudo docker compose ps
echo ""
echo "📊 查看日志: sudo docker compose logs -f"
