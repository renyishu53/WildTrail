"""
Redis服务 - 购物车、订单TTL、热点缓存、Dify会话管理

Windows 下 redis-py 对不可达主机的 socket_connect_timeout 不生效
（SYN 重传约21秒+内部重试，实测单次调用挂25秒以上），会导致所有
依赖 Redis 的请求（如带 token 的鉴权黑名单校验）排队超时。

因此 get_redis() 采用"原生 socket 探针 + 熔断"策略：
- 建池前先用原生 socket 做 1 秒 TCP 探测（Windows 下 settimeout 有效）；
- 探测失败立即抛 RedisUnavailableError，并进入 30 秒熔断冷却期，
  冷却期内所有调用直接快速失败，绝不让 redis-py 尝试长连接；
- Redis 恢复后（冷却期结束且探测通过）自动恢复正常连接。
"""
import json
import logging
import socket
import time
from typing import Any

import redis

from config import settings

logger = logging.getLogger(__name__)

_redis_pool: redis.Redis | None = None
_redis_down_until: float = 0.0
_PROBE_TIMEOUT = 1.0    # TCP 探测超时（秒）
_DOWN_COOLDOWN = 30.0   # 熔断冷却期（秒）


class RedisUnavailableError(redis.RedisError):
    """Redis 不可用（快速失败，调用方应降级处理）

    继承 redis.RedisError，保证所有已有的 except redis.RedisError
    降级逻辑都能捕获本异常。
    """


def _probe_redis() -> bool:
    """原生 socket TCP 探测，1秒内判定 Redis 是否可达。"""
    try:
        with socket.create_connection(
            (settings.REDIS_HOST, settings.REDIS_PORT), timeout=_PROBE_TIMEOUT
        ):
            return True
    except OSError:
        return False


def get_redis() -> redis.Redis:
    """获取Redis连接（单例连接池），不可达时快速失败并熔断。"""
    global _redis_pool, _redis_down_until

    now = time.monotonic()
    if now < _redis_down_until:
        raise RedisUnavailableError(
            f"Redis {settings.REDIS_HOST}:{settings.REDIS_PORT} 熔断冷却中"
        )

    if _redis_pool is None:
        if not _probe_redis():
            _redis_down_until = now + _DOWN_COOLDOWN
            logger.warning(
                "Redis %s:%s 不可达，进入 %.0f 秒熔断冷却",
                settings.REDIS_HOST, settings.REDIS_PORT, _DOWN_COOLDOWN,
            )
            raise RedisUnavailableError(
                f"Redis {settings.REDIS_HOST}:{settings.REDIS_PORT} 不可达"
            )
        _redis_pool = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD or None,
            db=settings.REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_pool


# ─── 购物车 ───────────────────────────────────────────────

def get_cart(user_id: int) -> list[dict]:
    """获取用户购物车（Redis不可用时返回空车，不阻断页面）"""
    try:
        r = get_redis()
        data = r.get(f"cart:{user_id}")
        if data:
            return json.loads(data)
    except redis.RedisError as e:
        logger.warning("Redis不可用，购物车返回空: %s", e)
    return []


def save_cart(user_id: int, items: list[dict]) -> None:
    """保存用户购物车（Redis不可用时跳过并提示）"""
    try:
        r = get_redis()
        r.set(f"cart:{user_id}", json.dumps(items, ensure_ascii=False))
    except redis.RedisError as e:
        logger.warning("Redis不可用，购物车保存跳过 user=%s: %s", user_id, e)


def clear_cart(user_id: int) -> None:
    """清空用户购物车（Redis不可用时跳过）"""
    try:
        r = get_redis()
        r.delete(f"cart:{user_id}")
    except redis.RedisError as e:
        logger.warning("Redis不可用，购物车清空跳过 user=%s: %s", user_id, e)


# ─── 订单TTL ──────────────────────────────────────────────

def set_order_ttl(order_id: str, ttl: int = 1800) -> None:
    """设置订单过期时间（默认30分钟；Redis不可用时由DB扫描兜底）"""
    try:
        r = get_redis()
        r.setex(f"order_ttl:{order_id}", ttl, "1")
    except redis.RedisError as e:
        logger.warning("Redis不可用，订单TTL设置跳过 order=%s: %s", order_id, e)


def remove_order_ttl(order_id: str) -> None:
    """删除订单过期标记（Redis不可用时跳过）"""
    try:
        r = get_redis()
        r.delete(f"order_ttl:{order_id}")
    except redis.RedisError as e:
        logger.warning("Redis不可用，订单TTL删除跳过 order=%s: %s", order_id, e)


def check_order_expired(order_id: str) -> bool:
    """检查订单是否已过期（Redis不可用时视为未过期，DB扫描兜底）"""
    try:
        r = get_redis()
        exists = r.get(f"order_ttl:{order_id}")
        return exists is None
    except redis.RedisError as e:
        logger.warning("Redis不可用，订单过期检查降级 order=%s: %s", order_id, e)
        return False


# ─── 热点缓存 ──────────────────────────────────────────────

def cache_hotspot(key: str, data: Any, ttl: int = 600) -> None:
    """设置热点数据缓存（Redis不可达时静默跳过并记录日志）"""
    try:
        r = get_redis()
        r.setex(f"hotspot:{key}", ttl, json.dumps(data, ensure_ascii=False, default=str))
    except redis.RedisError as e:
        logger.warning(f"Redis不可达，跳过热点缓存写入 key={key}: {e}")
    except (TypeError, ValueError) as e:
        logger.warning(f"热点缓存序列化失败 key={key}: {e}")


def get_hotspot(key: str) -> Any | None:
    """获取热点缓存数据（Redis不可达时返回None）"""
    try:
        r = get_redis()
        data = r.get(f"hotspot:{key}")
        if data:
            return json.loads(data)
    except redis.RedisError as e:
        logger.warning(f"Redis不可达，跳过热点缓存读取 key={key}: {e}")
    except json.JSONDecodeError as e:
        logger.warning(f"热点缓存数据损坏 key={key}: {e}")
    return None


# ─── Dify会话 ──────────────────────────────────────────────

def get_dify_conversation(user_id: int) -> str | None:
    """获取用户Dify会话ID（Redis不可用时返回None）"""
    try:
        r = get_redis()
        return r.get(f"dify:conv:{user_id}")
    except redis.RedisError as e:
        logger.warning("Redis不可用，Dify会话读取跳过 user=%s: %s", user_id, e)
        return None


def set_dify_conversation(user_id: int, conversation_id: str, ttl: int = 86400) -> None:
    """保存用户Dify会话ID（Redis不可用时跳过）"""
    try:
        r = get_redis()
        r.setex(f"dify:conv:{user_id}", ttl, conversation_id)
    except redis.RedisError as e:
        logger.warning("Redis不可用，Dify会话保存跳过 user=%s: %s", user_id, e)


def clear_dify_conversation(user_id: int) -> None:
    """清除用户Dify会话上下文（Redis不可用时跳过）"""
    try:
        r = get_redis()
        r.delete(f"dify:conv:{user_id}")
    except redis.RedisError as e:
        logger.warning("Redis不可用，Dify会话清除跳过 user=%s: %s", user_id, e)
