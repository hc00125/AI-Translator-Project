#!/usr/bin/env bash
# 健康检查脚本 - 检查服务是否正常运行

set -euo pipefail

echo "🔍 检查服务状态..."
echo ""

# 检查容器状态
echo "📦 容器状态:"
sudo docker compose ps
echo ""

# 检查后端健康
echo "🔧 后端服务健康检查:"
BACKEND_HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/docs || echo "000")
if [ "$BACKEND_HEALTH" = "200" ]; then
    echo "✅ 后端服务正常 (HTTP $BACKEND_HEALTH)"
else
    echo "❌ 后端服务异常 (HTTP $BACKEND_HEALTH)"
fi
echo ""

# 检查前端健康
echo "🎨 前端服务健康检查:"
FRONTEND_HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost/ || echo "000")
if [ "$FRONTEND_HEALTH" = "200" ]; then
    echo "✅ 前端服务正常 (HTTP $FRONTEND_HEALTH)"
else
    echo "❌ 前端服务异常 (HTTP $FRONTEND_HEALTH)"
fi
echo ""

# 检查磁盘空间
echo "💾 磁盘使用情况:"
df -h | grep -E '^/dev/|Filesystem'
echo ""

# 检查内存使用
echo "🧠 内存使用情况:"
free -h
echo ""

# 显示最近的日志（最后20行）
echo "📜 最近日志（后端）:"
sudo docker compose logs --tail=10 backend
echo ""
