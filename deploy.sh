#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "[1/3] 安装 Docker..."
  curl -fsSL https://get.docker.com | $SUDO sh
  $SUDO systemctl enable --now docker
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "[2/3] 安装 Docker Compose 插件..."
  if command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update -y
    $SUDO apt-get install -y docker-compose-plugin
  elif command -v yum >/dev/null 2>&1; then
    $SUDO yum install -y docker-compose-plugin
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf install -y docker-compose-plugin
  else
    echo "未检测到包管理器，无法自动安装 Docker Compose 插件。"
    echo "请手动安装后重试。"
    exit 1
  fi
fi

echo "[3/3] 构建并启动服务..."
$SUDO docker compose up -d --build

echo "✅ 部署完成："
echo "- 前端：http://<服务器IP>"
echo "- 后端：http://<服务器IP>:8000/docs"
