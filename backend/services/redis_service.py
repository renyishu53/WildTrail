"""
Redis服务 - 购物车、订单TTL、热点缓存、Dify会话管理
"""
import json
import logging
from typing import Any

import redis

from config import settings

logger = logging.getLogger(__name__)

_redis_pool: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """获取Redis连接（单例连接池）"""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD or None,
            db=settings.REDIS_DB,
            decode_responses=True,
        )
    return _redis_pool


# ─── 购物车 ───────────────────────────────────────────────

def get_cart(user_id: int) -> list[dict]:
    """获取用户购物车"""
    r = get_redis()
    data = r.get(f"cart:{user_id}")
    if data:
        return json.loads(data)
    return []


def save_cart(user_id: int, items: list[dict]) -> None:
    """保存用户购物车"""
    r = get_redis()
    r.set(f"cart:{user_id}", json.dumps(items, ensure_ascii=False))


def clear_cart(user_id: int) -> None:
    """清空用户购物车"""
    r = get_redis()
    r.delete(f"cart:{user_id}")


# ─── 订单TTL ──────────────────────────────────────────────

def set_order_ttl(order_id: str, ttl: int = 1800) -> None:
    """设置订单过期时间（默认30分钟）"""
    r = get_redis()
    r.setex(f"order_ttl:{order_id}", ttl, "1")


def remove_order_ttl(order_id: str) -> None:
    """删除订单过期标记"""
    r = get_redis()
    r.delete(f"order_ttl:{order_id}")


def check_order_expired(order_id: str) -> bool:
    """检查订单是否已过期"""
    r = get_redis()
    exists = r.get(f"order_ttl:{order_id}")
    return exists is None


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
    """获取用户Dify会话ID"""
    r = get_redis()
    return r.get(f"dify:conv:{user_id}")


def set_dify_conversation(user_id: int, conversation_id: str, ttl: int = 86400) -> None:
    """保存用户Dify会话ID"""
    r = get_redis()
    r.setex(f"dify:conv:{user_id}", ttl, conversation_id)


def clear_dify_conversation(user_id: int) -> None:
    """清除用户Dify会话上下文"""
    r = get_redis()
    r.delete(f"dify:conv:{user_id}")
