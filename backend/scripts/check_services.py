"""快速验证 Redis / ES 连通性。通过 REDIS_HOST/REDIS_PASS/ES_HOST/ES_PASS 配置。"""
import base64
import json
import os
import urllib.request
import redis

print("=== 连通性测试 ===\n")

redis_host = os.getenv("REDIS_HOST", "127.0.0.1")
redis_port = int(os.getenv("REDIS_PORT", "6379"))
redis_password = os.getenv("REDIS_PASS", "")
es_host = os.getenv("ES_HOST", "127.0.0.1")
es_port = int(os.getenv("ES_PORT", "9200"))
es_password = os.getenv("ES_PASS", "")

# Redis
try:
    r = redis.Redis(
        host=redis_host,
        port=redis_port,
        password=redis_password or None,
        socket_connect_timeout=5,
    )
    r.ping()
    print(f'✅ Redis 连接成功 ({redis_host}:{redis_port})')
except Exception as e:
    print(f'❌ Redis 连接失败: {e}')

# ES (用 urllib 避免依赖 requests)
try:
    es_url = f'http://{es_host}:{es_port}'
    req = urllib.request.Request(es_url)
    auth = f'elastic:{es_password}'
    req.add_header('Authorization', 'Basic ' + base64.b64encode(auth.encode()).decode())
    with urllib.request.urlopen(req, timeout=5) as resp:
        info = json.loads(resp.read())
        ver = info.get('version', {}).get('number', '?')
    print(f'✅ ES 连接成功 ({es_host}:{es_port}, 版本 {ver})')

    # 检查 IK 插件
    req2 = urllib.request.Request(f'{es_url}/_nodes/plugins')
    req2.add_header('Authorization', 'Basic ' + base64.b64encode(auth.encode()).decode())
    with urllib.request.urlopen(req2, timeout=5) as resp2:
        plugins_text = resp2.read().decode()
        has_ik = 'analysis-ik' in plugins_text
        print(f'   IK 分词器: {"✅ 已安装" if has_ik else "❌ 未安装（中文搜索会受影响）"}')
except Exception as e:
    print(f'❌ ES 连接失败: {e}')

print('\n=== 结论 ===')
print('→ 如果都通: python scripts/init_es.py')
print('→ 如果不通: 检查虚拟机上的 ES 和 Redis 是否在运行')
