# 山野智行 — 云服务器部署指南

> **版本**：v1.0
> **日期**：2026-06-29
> **适用环境**：CentOS 7 / Ubuntu 20.04+，建议 4GB 内存以上

---

## 目录

1. [前提条件](#1-前提条件)
2. [部署架构概览](#2-部署架构概览)
3. [Dify 部署位置说明](#3-dify-部署位置说明)
4. [部署步骤](#4-部署步骤)
5. [配置调整清单](#5-配置调整清单)
6. [启动与验证](#6-启动与验证)
7. [常见问题](#7-常见问题)

---

## 1. 前提条件

### 1.1 云服务器环境

| 项目 | 要求 |
|------|------|
| 操作系统 | CentOS 7+ / Ubuntu 20.04+ |
| 内存 | 建议 4GB 以上（Dify 4 容器 + ES + Redis + MySQL） |
| 磁盘 | 建议 40GB 以上 |
| 开放端口 | 80（HTTP）、443（HTTPS）、22（SSH） |
| 公网 IP | 必须有，用于支付宝回调 |

### 1.2 需安装的软件

| 软件 | 版本 | 用途 |
|------|------|------|
| Docker | 20.10+ | 容器化运行 ES、Redis、Nginx、Dify |
| Docker Compose | 2.0+ | 编排多容器 |
| Python | 3.10+ | 运行 FastAPI 后端 |
| MySQL | 8.0 | 业务数据库（可直接安装或 Docker） |
| Node.js | 18+ | 构建前端（仅构建时需要） |
| Git | 2.0+ | 拉取代码 |

### 1.3 第三方服务账号

| 服务 | 说明 |
|------|------|
| 支付宝开放平台 | 需签约正式商户，获取 APP_ID、公私钥 |
| 阿里云短信服务 | 号码认证 + 短信签名需审核通过 |
| 域名（可选） | 建议绑定域名，用于 HTTPS 和正式回调地址 |

---

## 2. 部署架构概览

```
┌─────────────────────────────────────────────────────┐
│                     云服务器                          │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌───────────────────┐  │
│  │  Nginx   │  │ FastAPI  │  │  Dify (Docker)    │  │
│  │ :80      │──│ :8000    │──│  api   :5001       │  │
│  │ (Docker) │  │ (直接运行) │  │  worker           │  │
│  └──────────┘  └────┬─────┘  │  pg     :5432      │  │
│                     │        │  redis  :6378      │  │
│  ┌──────────┐       │        └───────────────────┘  │
│  │  MySQL   │       │                               │
│  │  :3306   │◄──────┤                               │
│  │ (直接安装) │       │                               │
│  └──────────┘       │                               │
│                     │        ┌───────────────────┐  │
│  ┌──────────┐       │        │  ES + Redis       │  │
│  │ 前端静态文件│       │        │  (Docker Compose)  │  │
│  │ /dist    │       └────────│  ES    :9200       │  │
│  │ (Nginx)  │                │  Redis :6379       │  │
│  └──────────┘                └───────────────────┘  │
│                                                     │
└─────────────────────────────────────────────────────┘
```

**数据流说明：**

- 用户请求 → Nginx(:80) → FastAPI(:8000)
- 前端静态文件由 Nginx 直接返回（`/usr/share/nginx/html`）
- FastAPI 连接本地 MySQL、Docker 中的 Redis 和 ES
- AI 对话：FastAPI → Dify API(:5001) → 流式返回
- 支付回调：支付宝 → 公网 IP/域名 → Nginx → FastAPI

---

## 3. Dify 部署位置说明

### 3.1 核心结论：本机部署即可，无需单独云服务器

Dify 是**无状态**的 API 服务，后端通过 HTTP 调用 Dify 的 `/v1/chat-messages` 接口。只要 `DIFY_BASE_URL` 能被 FastAPI 访问到即可。

| 部署方式 | 可行性 | 说明 |
|----------|--------|------|
| **本机 Docker（推荐）** | 可行 | Dify 和 FastAPI 在同一台云服务器上，`DIFY_BASE_URL=http://localhost:5001` |
| 另一台云服务器 | 可行 | 需要配置 `DIFY_BASE_URL=http://<另一台IP>:5001`，注意防火墙 |
| 本机直接安装 | 可行 | Dify 官方推荐 Docker 部署，不推荐直接安装 |

### 3.2 本机部署的架构

```
同一台云服务器
├── Docker Compose (docker-compose.dify.yml)
│   ├── dify-api       :5001   ← FastAPI 调用
│   ├── dify-worker            ← 后台任务
│   ├── dify-db        :5432   ← Dify 自己的 PostgreSQL
│   └── dify-redis     :6378   ← Dify 自己的 Redis（注意端口6378，避免冲突）
│
├── Docker Compose (docker-compose.yml)
│   ├── shanye-es      :9200
│   ├── shanye-redis   :6379
│   └── shanye-nginx   :80
│
└── 直接运行
    ├── MySQL           :3306
    └── FastAPI         :8000  (uvicorn)
```

### 3.3 为什么 Dify 不打包进主 docker-compose.yml？

两个 compose 文件职责分离：

- `docker-compose.yml`：业务基础设施（ES + Redis + Nginx），与项目代码耦合
- `docker-compose.dify.yml`：AI 服务独立栈，可独立升级/启停，不影响主业务

### 3.4 Dify 对话流（工作流）存储在哪里？

Dify 的对话流（工作流/应用配置）存储在 Dify 自己的 PostgreSQL（`dify-db` 容器）中，通过卷 `dify_storage` 持久化。只要不删除 Docker 卷，重启不会丢失。

---

## 4. 部署步骤

### 步骤 1：服务器基础环境

```bash
# 更新系统
sudo yum update -y                    # CentOS
sudo apt update && sudo apt upgrade -y # Ubuntu

# 安装 Docker
curl -fsSL https://get.docker.com | bash
sudo systemctl enable docker
sudo systemctl start docker

# 安装 Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 安装 Python 3.10+
sudo yum install -y python3 python3-pip  # CentOS
sudo apt install -y python3 python3-pip  # Ubuntu

# 安装 MySQL 8.0
sudo yum install -y mysql-server         # CentOS
sudo apt install -y mysql-server         # Ubuntu
sudo systemctl enable mysqld
sudo systemctl start mysqld

# 安装 Node.js 18+（仅构建时需要）
curl -fsSL https://rpm.nodesource.com/setup_18.x | sudo bash -  # CentOS
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo bash -  # Ubuntu
sudo yum install -y nodejs  # 或 apt install -y nodejs
```

### 步骤 2：创建数据库

```bash
mysql -u root -p
```

```sql
CREATE DATABASE shanye_zhixing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'shanye'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON shanye_zhixing.* TO 'shanye'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### 步骤 3：拉取代码

```bash
cd /opt
git clone <your-repo-url> shanye_zhixing
cd shanye_zhixing
```

### 步骤 4：配置生产环境变量

```bash
# 复制并编辑生产配置
cp .env.dev .env.prod
vim .env.prod
```

需要修改的关键配置（详见 [第5节](#5-配置调整清单)）：

- `MYSQL_HOST` / `MYSQL_PASS`：指向本地 MySQL
- `REDIS_HOST`：改为 `127.0.0.1`（Docker Redis 在本地）
- `ES_HOST`：改为 `127.0.0.1`（Docker ES 在本地）
- `ES_USER`：改为 `elastic`
- `ALIPAY_GATEWAY`：改为正式环境 `https://openapi.alipay.com/gateway.do`
- `ALIPAY_NOTIFY_URL` / `ALIPAY_RETURN_URL`：改为公网域名或 IP
- `FRONTEND_URL`：改为公网域名或 IP
- `DIFY_BASE_URL`：`http://localhost:5001`（本机部署）

### 步骤 5：启动基础设施容器

```bash
# 启动 ES + Redis + Nginx
docker-compose up -d

# 启动 Dify AI 服务（独立 compose 文件）
docker-compose -f docker-compose.dify.yml up -d
```

验证容器状态：

```bash
docker ps
# 应看到 7 个容器：shanye-es, shanye-redis, shanye-nginx, dify-api, dify-worker, dify-db, dify-redis
```

### 步骤 6：初始化 Dify 应用

```bash
# 检查 Dify 是否启动成功
curl http://localhost:5001/v1/chat-messages -H "Authorization: Bearer app-YS4fmELgvAQPHQ9YXXMDhta9" -H "Content-Type: application/json" -d '{"inputs":{},"query":"你好","response_mode":"streaming","user":"test"}'
```

如果返回流式数据，说明 Dify 就绪；如果返回 401，需要登录 Dify 管理后台重新生成 API Key。

**Dify 管理后台地址**：`http://<服务器IP>:5001`（首次需设置管理员账号）

### 步骤 7：安装 Python 依赖并启动后端

```bash
cd backend
pip install -r requirements.txt

# 确保 alipay 目录下有正确的公私钥文件
ls alipay/

# 启动 FastAPI（生产环境建议用 gunicorn + uvicorn worker）
nohup uvicorn main:app --host 0.0.0.0 --port 8000 > /var/log/shanye.log 2>&1 &
```

### 步骤 8：构建并部署前端

```bash
cd frontend
npm install
npm run build
# 构建产物在 frontend/dist/
```

Nginx 已配置为读取 `./frontend/dist` 目录（通过 `docker-compose.yml` 的卷挂载），无需额外操作。

### 步骤 9：配置防火墙

```bash
# 开放 80 端口
sudo firewall-cmd --add-port=80/tcp --permanent   # CentOS
sudo ufw allow 80/tcp                              # Ubuntu

# 如果使用 HTTPS
sudo firewall-cmd --add-port=443/tcp --permanent
sudo ufw allow 443/tcp

# 重载防火墙
sudo firewall-cmd --reload
sudo ufw reload
```

---

## 5. 配置调整清单

以下是 `.env.prod` 中需要从开发环境改为生产环境的关键配置：

| 配置项 | 开发环境值 | 生产环境值 | 说明 |
|--------|-----------|-----------|------|
| `SHANYE_ENV` | `dev` | `prod` | 环境标识 |
| `DEBUG` | `true` | `false` | 关闭调试模式 |
| `MYSQL_HOST` | `127.0.0.1` | `127.0.0.1` | 不变 |
| `MYSQL_PASS` | `root` | 实际密码 | 改为生产数据库密码 |
| `REDIS_HOST` | `192.168.160.102` | `127.0.0.1` | Docker Redis 在本地 |
| `ES_HOST` | `192.168.160.102` | `127.0.0.1` | Docker ES 在本地 |
| `ES_USER` | `elastic` | `elastic` | 不变 |
| `DIFY_BASE_URL` | `http://localhost` | `http://localhost:5001` | 加上端口号 |
| `ALIPAY_GATEWAY` | 沙箱地址 | `https://openapi.alipay.com/gateway.do` | 正式环境 |
| `ALIPAY_NOTIFY_URL` | natapp 地址 | `https://你的域名/api/payment/callback` | 公网可访问 |
| `ALIPAY_RETURN_URL` | natapp 地址 | `https://你的域名/api/payment/callback` | 公网可访问 |
| `FRONTEND_URL` | `http://localhost:5173` | `https://你的域名` | 生产前端地址 |
| `ALIYUN_SMS_MOCK` | `false` | `false` | 生产环境必须 false |
| `SMS_VERIFY_REQUIRED` | `true` | `true` | 不变 |

### 5.1 Nginx 配置修改

编辑 `nginx/nginx.conf`，将 `upstream` 地址改为本地：

```nginx
upstream fastapi_backend {
    server 127.0.0.1:8000;   # 原来是 192.168.56.1
}
```

修改后重启 Nginx 容器：

```bash
docker-compose restart nginx
```

---

## 6. 启动与验证

### 6.1 完整启动顺序

```bash
# 1. 基础服务
docker-compose up -d                              # ES + Redis + Nginx
docker-compose -f docker-compose.dify.yml up -d   # Dify

# 2. 后端
cd backend && nohup uvicorn main:app --host 0.0.0.0 --port 8000 > /var/log/shanye.log 2>&1 &

# 3. 前端构建（代码更新时）
cd frontend && npm run build
```

### 6.2 验证清单

| 验证项 | 命令/方法 | 预期结果 |
|--------|----------|---------|
| 容器状态 | `docker ps` | 7 个容器 Running |
| 后端健康 | `curl http://localhost:8000/api/health` | 返回 200 |
| 前端页面 | 浏览器访问 `http://服务器IP` | 显示首页 |
| AI 对话 | 前端进入 AI 助手页面，发送消息 | 流式返回回答 |
| 支付回调 | 支付宝沙箱测试支付 | 订单状态正确更新 |
| 短信验证 | 注册页面获取验证码 | 手机收到短信 |

### 6.3 日志查看

```bash
# 后端日志
tail -f /var/log/shanye.log

# Docker 容器日志
docker logs shanye-es -f
docker logs shanye-redis -f
docker logs shanye-nginx -f
docker logs dify-api -f
```

---

## 7. 常见问题

### 7.1 Dify 返回 "AI 助手暂时无法响应"

**原因**：FastAPI 无法连接到 Dify API。

**排查**：
```bash
# 检查 Dify 容器是否运行
docker ps | grep dify

# 检查 Dify API 是否可用
curl http://localhost:5001/v1/chat-messages \
  -H "Authorization: Bearer app-YS4fmELgvAQPHQ9YXXMDhta9" \
  -H "Content-Type: application/json" \
  -d '{"inputs":{},"query":"测试","response_mode":"streaming","user":"1"}'
```

### 7.2 前端页面 502 错误

**原因**：Nginx 无法连接到 FastAPI 后端。

**排查**：
```bash
# 检查后端是否运行
ps aux | grep uvicorn

# 检查 nginx upstream 配置
cat nginx/nginx.conf | grep server
# 应为 server 127.0.0.1:8000;
```

### 7.3 ES 搜索不可用

**原因**：ES 容器未启动或认证失败。

**排查**：
```bash
# 检查 ES 状态
curl -u elastic:[REDACTED] http://localhost:9200
```

### 7.4 支付回调收不到

**原因**：回调地址不可达。

**排查**：
- 确认 `ALIPAY_NOTIFY_URL` 是公网可访问的地址
- 如果是域名，确认 DNS 已解析
- 检查防火墙 80/443 端口是否开放
- 正式环境不需要 natapp 内网穿透

### 7.5 Dify 数据丢失

**原因**：Docker 卷被删除。

**预防**：
```bash
# 查看卷
docker volume ls | grep dify

# 备份卷
docker run --rm -v dify_storage:/data -v $(pwd):/backup alpine tar czf /backup/dify_storage_backup.tar.gz -C /data .
```

---

> **文档结束** — 如有问题请按上述排查步骤逐项检查。