#!/bin/bash
# ============================================
# 快速启动（仅 ES + Redis，不改动已有 Nginx）
# ============================================
set -e

# 1. 释放端口（如果虚拟机直装服务占用了）
sudo systemctl stop elasticsearch 2>/dev/null || true
sudo systemctl stop redis 2>/dev/null || true

# 2. ES 内核参数
sudo sysctl -w vm.max_map_count=262144 2>/dev/null
grep -q "vm.max_map_count" /etc/sysctl.conf || \
    echo "vm.max_map_count=262144" | sudo tee -a /etc/sysctl.conf

# 3. 只启动 ES + Redis（不动已有 Nginx）
docker compose -f /opt/shanye/docker-compose.yml up -d elasticsearch redis

echo "✅ ES + Redis 已启动"
docker ps --format '{{.Names}}\t{{.Status}}' | grep shanye
