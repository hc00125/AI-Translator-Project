#!/usr/bin/env bash
# 部署前配置验证脚本

set -euo pipefail

echo "🔍 AI Translator Project - 部署前配置检查"
echo "=========================================="
echo ""

ERRORS=0
WARNINGS=0

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查函数
check_file() {
    if [ -f "$1" ]; then
        echo -e "${GREEN}✓${NC} 文件存在: $1"
        return 0
    else
        echo -e "${RED}✗${NC} 文件缺失: $1"
        ((ERRORS++))
        return 1
    fi
}

check_dir() {
    if [ -d "$1" ]; then
        echo -e "${GREEN}✓${NC} 目录存在: $1"
        return 0
    else
        echo -e "${YELLOW}⚠${NC} 目录不存在: $1 (会自动创建)"
        ((WARNINGS++))
        return 1
    fi
}

check_content() {
    local file=$1
    local pattern=$2
    local description=$3
    
    if grep -q "$pattern" "$file" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} $description"
        return 0
    else
        echo -e "${RED}✗${NC} $description - 未找到: $pattern"
        ((ERRORS++))
        return 1
    fi
}

check_no_content() {
    local file=$1
    local pattern=$2
    local description=$3
    
    if ! grep -q "$pattern" "$file" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} $description"
        return 0
    else
        echo -e "${RED}✗${NC} $description - 发现问题内容: $pattern"
        ((ERRORS++))
        return 1
    fi
}

echo "📦 [1/6] 检查核心配置文件"
echo "---"
check_file "docker-compose.yml"
check_file "backend/Dockerfile"
check_file "frontend-vue/Dockerfile"
check_file "frontend-vue/nginx.conf"
check_file "deploy.sh"
echo ""

echo "📁 [2/6] 检查目录结构"
echo "---"
check_dir "backend"
check_dir "frontend-vue"
check_dir "backend/uploads"
check_dir "backend/results"
echo ""

echo "📄 [3/6] 检查 .dockerignore 文件"
echo "---"
check_file "backend/.dockerignore"
check_file "frontend-vue/.dockerignore"
echo ""

echo "🔧 [4/6] 检查依赖文件"
echo "---"
check_file "backend/requirements.txt"
check_file "frontend-vue/package.json"
check_content "backend/requirements.txt" "fastapi" "后端包含 fastapi"
check_content "backend/requirements.txt" "uvicorn" "后端包含 uvicorn"
check_content "frontend-vue/package.json" "vue" "前端包含 vue"
check_content "frontend-vue/package.json" "axios" "前端包含 axios"
echo ""

echo "🌐 [5/6] 检查 nginx 配置（关键）"
echo "---"
check_content "frontend-vue/nginx.conf" "proxy_pass.*backend:8000" "Nginx 使用正确的后端服务名 'backend'"
check_no_content "frontend-vue/nginx.conf" "ai-translator-backend" "Nginx 没有使用错误的服务名"
check_no_content "frontend-vue/nginx.conf" "localhost:8000" "Nginx 没有使用 localhost"
check_content "frontend-vue/nginx.conf" "client_max_body_size.*100M" "文件上传限制已设置"
echo ""

echo "🔌 [6/6] 检查 docker-compose.yml 配置"
echo "---"
check_content "docker-compose.yml" "container_name: ai-translator-backend" "后端容器名正确"
check_content "docker-compose.yml" "container_name: ai-translator-frontend" "前端容器名正确"
check_content "docker-compose.yml" '"8000:8000"' "后端端口映射正确"
check_content "docker-compose.yml" '"80:80"' "前端端口映射正确"
check_content "docker-compose.yml" "networks:" "网络配置存在"
check_content "docker-compose.yml" "ai-translator-network" "自定义网络已定义"
echo ""

echo "=========================================="
echo "检查完成！"
echo ""

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✓ 所有检查通过！可以开始部署。${NC}"
    echo ""
    echo "下一步："
    echo "  1. 上传代码到服务器"
    echo "  2. 运行: chmod +x deploy.sh"
    echo "  3. 运行: sudo bash deploy.sh"
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠ 发现 $WARNINGS 个警告，但可以继续部署。${NC}"
    exit 0
else
    echo -e "${RED}✗ 发现 $ERRORS 个错误，请修复后再部署！${NC}"
    echo ""
    echo "建议操作："
    echo "  1. 检查上述标记为 ✗ 的项目"
    echo "  2. 参考 DEPLOYMENT_CHECKLIST.md 进行修复"
    echo "  3. 重新运行此脚本验证"
    exit 1
fi
