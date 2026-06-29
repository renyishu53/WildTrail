"""快速验证 Redis / ES 连通性（仅需 redis 包）"""
import json, urllib.request, urllib.error
import redis

print("=== 连通性测试 ===\n")

# Redis
try:
    r = redis.Redis(host='192.168.56.101', port=6379, password='[REDACTED]', socket_connect_timeout=5)
    r.ping()
    print('✅ Redis 连接成功 (192.168.56.101:6379, 密码 [REDACTED])')
except Exception as e:
    print(f'❌ Redis 连接失败: {e}')

# ES (用 urllib 避免依赖 requests)
try:
    req = urllib.request.Request('http://192.168.56.101:9200')
    auth = 'elastic:[REDACTED]'
    # 手动设置 Basic Auth
    import base64
    req.add_header('Authorization', 'Basic ' + base64.b64encode(auth.encode()).decode())
    with urllib.request.urlopen(req, timeout=5) as resp:
        info = json.loads(resp.read())
        ver = info.get('version', {}).get('number', '?')
        print(f'✅ ES 连接成功 (192.168.56.101:9200, 版本 {ver})')

    # 检查 IK 插件
    req2 = urllib.request.Request('http://192.168.56.101:9200/_nodes/plugins')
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
