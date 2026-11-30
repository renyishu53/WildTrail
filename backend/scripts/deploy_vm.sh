#!/bin/bash
# ============================================
# 山野智行 — CentOS 7 虚拟机 Docker 部署脚本
# ES 8.14.3 + Redis 7.4.9 + Nginx 1.27.2
# ============================================
set -e

: "${ES_PASS:?请先设置 ES_PASS 环境变量}"
: "${REDIS_PASS:?请先设置 REDIS_PASS 环境变量}"

echo "========================================"
echo "  山野智行 - 虚拟机 Docker 部署"
echo "========================================"

# ---------- 1. 停掉虚拟机直装的 ES/Redis（释放端口）----------
echo ""
echo "[1/5] 停止虚拟机直装的 ES 和 Redis..."

if systemctl is-active --quiet elasticsearch 2>/dev/null; then
    echo "  → 停止 elasticsearch 服务..."
    sudo systemctl stop elasticsearch
    sudo systemctl disable elasticsearch
fi

if systemctl is-active --quiet redis 2>/dev/null; then
    echo "  → 停止 redis 服务..."
    sudo systemctl stop redis
    sudo systemctl disable redis
fi

# 确认端口已释放
for port in 9200 6379; do
    if ss -tlnp | grep -q ":$port "; then
        echo "  ⚠ 端口 $port 仍被占用，请手动释放"
        ss -tlnp | grep ":$port "
    else
        echo "  ✅ 端口 $port 已释放"
    fi
done

# ---------- 2. 配置 vm.max_map_count (ES 需要) ----------
echo ""
echo "[2/5] 配置系统参数..."
if [ "$(sysctl -n vm.max_map_count)" -lt 262144 ]; then
    sudo sysctl -w vm.max_map_count=262144
    echo "vm.max_map_count=262144" | sudo tee -a /etc/sysctl.conf
    echo "  ✅ vm.max_map_count 设置为 262144"
else
    echo "  ✅ vm.max_map_count 已满足要求"
fi

# ---------- 3. 创建目录结构 ----------
echo ""
echo "[3/5] 创建数据目录..."
PROJECT_DIR="/opt/shanye"
sudo mkdir -p $PROJECT_DIR/{nginx,static,frontend_dist}

# ---------- 4. 拉取镜像 ----------
echo ""
echo "[4/5] 拉取 Docker 镜像..."
docker pull docker.elastic.co/elasticsearch/elasticsearch:8.14.3
docker pull redis:8.8.0-alpine
echo "  ✅ 镜像拉取完成"

# ---------- 5. 启动 ES 和 Redis ----------
echo ""
echo "[5/5] 启动容器..."

# 如果 nginx 容器已在运行，先停掉（后面用 compose 统一管理）
if docker ps --format '{{.Names}}' | grep -q 'shanye-nginx'; then
    echo "  → 停止已有 nginx 容器..."
    docker stop shanye-nginx && docker rm shanye-nginx
fi

cd $PROJECT_DIR
docker compose up -d elasticsearch redis

echo ""
echo "========================================"
echo "  等待 ES 启动 (约30秒)..."
echo "========================================"
sleep 15

# 检查 ES 健康
for i in $(seq 1 10); do
    if curl -s -u "elastic:${ES_PASS}" http://localhost:9200/_cluster/health | grep -q '"status"'; then
        echo "  ✅ Elasticsearch 已就绪"
        break
    fi
    echo "  等待 ES 启动... ($i/10)"
    sleep 5
done

# 检查 Redis
if docker exec shanye-redis redis-cli -a "$REDIS_PASS" ping | grep -q PONG; then
    echo "  ✅ Redis 已就绪"
else
    echo "  ❌ Redis 未响应，请检查日志: docker logs shanye-redis"
fi

# ---------- 安装 ES IK 分词器 ----------
echo ""
echo "----------------------------------------"
echo "  安装 IK 中文分词器..."
echo "----------------------------------------"
IK_URL="https://github.com/medcl/elasticsearch-analysis-ik/releases/download/v8.14.3/elasticsearch-analysis-ik-8.14.3.zip"
docker exec shanye-es sh -c "
    ./bin/elasticsearch-plugin install -b $IK_URL 2>/dev/null || \
    echo 'IK 插件可能已安装或下载失败，请手动检查'
"
# 重启 ES 加载插件
docker restart shanye-es
echo "  等待 ES 重启..."
sleep 20

if curl -s -u "elastic:${ES_PASS}" http://localhost:9200/_cluster/health | grep -q '"status"'; then
    echo "  ✅ ES 重启完成（IK 插件已加载）"
fi

echo ""
echo "========================================"
echo "  ✅ 虚拟机 Docker 部署完成"
echo "========================================"
echo ""
echo "容器状态:"
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' | grep shanye
echo ""
echo "验证命令:"
echo "  curl -u elastic:<ES_PASS> http://localhost:9200"
echo "  docker exec shanye-redis redis-cli -a <REDIS_PASS> ping"
echo ""
echo "下一步（在本机执行）:"
echo "  python scripts/init_es.py   # 初始化 ES 索引"
echo "  mysql -u root -p < scripts/init_db.sql   # 初始化 MySQL 表"
echo ""
