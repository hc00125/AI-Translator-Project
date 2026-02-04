# 🚀 部署前检查清单

## 📋 必须检查的项目

### 1. Docker 配置文件

#### ✅ docker-compose.yml
- [x] 服务名称正确（backend, frontend）
- [x] 端口映射正确（80:80, 8000:8000）
- [x] volumes 路径正确
- [x] 网络配置存在
- [x] 健康检查配置完整

#### ✅ backend/Dockerfile
- [x] Python 基础镜像版本合适（3.10-slim）
- [x] 工作目录设置（/app）
- [x] 依赖安装命令正确
- [x] 暴露端口 8000
- [x] 启动命令正确

#### ✅ frontend-vue/Dockerfile
- [x] 使用多阶段构建
- [x] Node.js 版本合适（18-alpine）
- [x] nginx 配置复制正确
- [x] 暴露端口 80

---

### 2. Nginx 配置

#### ✅ frontend-vue/nginx.conf
- [x] 监听端口 80
- [x] 根目录配置正确（/usr/share/nginx/html）
- [x] gzip 压缩启用
- [x] **API 代理配置使用正确的服务名** → `http://backend:8000/`
  - ❌ 不要使用: `http://ai-translator-backend:8000/`
  - ❌ 不要使用: `http://localhost:8000/`
- [x] 文件上传大小限制（100M）
- [x] 超时设置合理（600s）

---

### 3. 环境变量配置

#### ✅ frontend-vue/.env.production
- [x] `VITE_API_BASE_URL=/api`（使用相对路径通过 nginx 代理）

#### 📝 backend/.env（可选，运行时创建）
如果需要固定配置，从 `.env.example` 复制并修改：
```bash
cp backend/.env.example backend/.env
```

---

### 4. .dockerignore 文件

#### ✅ backend/.dockerignore
- [x] 排除 `__pycache__/`
- [x] 排除 `venv/`, `env/`
- [x] 排除 `uploads/`, `results/` 内容
- [x] 排除 `.git/`
- [x] 排除 `*.md` 文档

#### ✅ frontend-vue/.dockerignore
- [x] 排除 `node_modules/`
- [x] 排除 `dist/`
- [x] 排除 `.git/`
- [x] 排除 IDE 配置文件

---

### 5. 依赖文件检查

#### ✅ backend/requirements.txt
必须包含：
- [x] fastapi
- [x] uvicorn[standard]
- [x] python-multipart
- [x] pymupdf
- [x] langchain-ollama / langchain-openai

#### ✅ frontend-vue/package.json
必须包含：
- [x] vue
- [x] axios
- [x] element-plus
- [x] pinia

---

## 🔍 部署前自检命令

### 本地测试（可选）
```bash
# 1. 构建镜像（检查是否有错误）
docker compose build

# 2. 启动服务
docker compose up -d

# 3. 检查容器状态
docker compose ps

# 4. 查看日志
docker compose logs -f

# 5. 测试访问
curl http://localhost/
curl http://localhost:8000/docs
```

---

## 🌐 服务器部署步骤

### 1. 环境准备
```bash
# 检查 Docker 版本
docker --version  # 应该 ≥ 20.10
docker compose version  # 应该 ≥ 2.0

# 检查磁盘空间
df -h  # 至少需要 5GB 可用空间

# 检查内存
free -h  # 建议至少 2GB
```

### 2. 上传代码
```bash
# 方式一：Git 克隆（推荐）
cd /www/wwwroot/
git clone <仓库地址> AI-Translator-Project
cd AI-Translator-Project

# 方式二：手动上传
# 使用 FTP/SFTP 上传整个项目目录
```

### 3. 创建必要目录
```bash
mkdir -p backend/uploads backend/results
chmod -R 755 backend/uploads backend/results
```

### 4. 执行部署
```bash
# 给脚本执行权限
chmod +x deploy.sh update.sh health-check.sh

# 执行部署
sudo bash deploy.sh
```

### 5. 验证部署
```bash
# 检查服务状态
sudo docker compose ps

# 应该看到两个容器都是 Up 状态：
# ai-translator-backend    Up (healthy)
# ai-translator-frontend   Up (healthy)

# 运行健康检查
bash health-check.sh
```

---

## 🔐 安全配置（生产环境）

### 1. 防火墙配置
```bash
# Ubuntu/Debian
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS（如果配置了）
sudo ufw enable

# CentOS/RHEL
sudo firewall-cmd --permanent --add-service=ssh
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

### 2. HTTPS 配置（推荐）

#### 使用 Certbot（免费 SSL 证书）
```bash
# 安装 Certbot
sudo apt install certbot python3-certbot-nginx

# 申请证书
sudo certbot --nginx -d yourdomain.com

# 自动续期
sudo certbot renew --dry-run
```

#### 或使用宝塔面板
1. 宝塔 → 网站 → 你的站点 → SSL
2. 选择 Let's Encrypt 免费证书
3. 申请并部署

### 3. 修改默认端口（可选）
如果不希望暴露后端 8000 端口，可以修改 `docker-compose.yml`：
```yaml
services:
  backend:
    ports:
      - "127.0.0.1:8000:8000"  # 只监听本地，不对外开放
```

---

## 📊 监控和维护

### 日常维护命令
```bash
# 查看日志
sudo docker compose logs -f backend
sudo docker compose logs -f frontend

# 重启服务
sudo docker compose restart

# 停止服务
sudo docker compose down

# 更新代码后重新部署
git pull
sudo docker compose up -d --build

# 或使用快捷脚本
bash update.sh
```

### 清理空间
```bash
# 清理未使用的镜像和容器
sudo docker system prune -a

# 清理旧的翻译结果（定期执行）
cd /www/wwwroot/AI-Translator-Project/backend/results
find . -type f -mtime +7 -delete  # 删除7天前的文件
```

---

## ⚠️ 常见问题快速修复

### 容器无法启动
```bash
# 查看详细错误
sudo docker compose logs

# 重新构建
sudo docker compose down
sudo docker compose build --no-cache
sudo docker compose up -d
```

### 前端502错误
```bash
# 检查后端是否启动
sudo docker compose ps backend

# 检查网络连通性
sudo docker exec ai-translator-frontend ping backend -c 3

# 重启前端容器
sudo docker compose restart frontend
```

### 端口被占用
```bash
# 查看占用端口的进程
sudo netstat -tulnp | grep -E ':(80|8000)'

# 修改端口
# 编辑 docker-compose.yml，改为其他端口
ports:
  - "8080:80"
  - "8001:8000"
```

---

## ✅ 部署成功标志

当看到以下结果时，说明部署成功：

1. **容器状态正常**
   ```bash
   $ sudo docker compose ps
   NAME                        STATUS
   ai-translator-backend       Up (healthy)
   ai-translator-frontend      Up (healthy)
   ```

2. **前端可以访问**
   - 浏览器打开 `http://服务器IP`
   - 看到上传界面

3. **后端 API 文档可访问**
   - 浏览器打开 `http://服务器IP:8000/docs`
   - 看到 Swagger API 文档

4. **可以上传文件**
   - 选择一个小的 PDF 文件
   - 点击上传
   - 看到任务列表出现

---

## 📞 获取帮助

如遇问题，请提供以下信息：

1. 系统信息
   ```bash
   uname -a
   docker --version
   docker compose version
   ```

2. 容器状态
   ```bash
   sudo docker compose ps
   sudo docker compose logs --tail=50
   ```

3. 网络状态
   ```bash
   sudo docker network inspect ai-translator-network
   ```

---

**检查清单版本：** v1.0  
**最后更新：** 2026-02-02  
**适用版本：** AI-Translator-Project v1.0
