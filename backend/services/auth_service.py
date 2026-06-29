"""
认证服务 - JWT令牌创建、验证、黑名单管理
"""
import uuid
from datetime import datetime, timedelta

import jwt

from config import settings
from services.redis_service import get_redis


def create_access_token(user_id: int, role: str, identity: str) -> str:
    """创建访问令牌 (30分钟有效期)"""
    now = datetime.utcnow()
    payload = {
        "sub": str(user_id),  # JWT规范要求sub为字符串
        "role": role,
        "identity": identity,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    """创建刷新令牌 (7天有效期)"""
    now = datetime.utcnow()
    payload = {
        "sub": str(user_id),  # JWT规范要求sub为字符串
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def verify_token(token: str) -> dict | None:
    """验证JWT令牌，返回payload或None"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def blacklist_token(access_token: str) -> bool:
    """
    将访问令牌加入黑名单
    从token中提取jti和过期时间，在Redis中设置TTL
    """
    payload = verify_token(access_token)
    if payload is None:
        return False
    jti = payload.get("jti")
    if not jti:
        return False
    # 计算剩余有效时间
    exp = payload.get("exp")
    now = datetime.utcnow()
    ttl = int((datetime.utcfromtimestamp(exp) - now).total_seconds()) if exp else 0
    if ttl <= 0:
        return False
    get_redis().setex(f"blacklist:{jti}", ttl, "1")
    return True


def refresh_access_token(refresh_token: str) -> int | None:
    """
    使用刷新令牌获取新的访问令牌
    返回user_id或None
    """
    payload = verify_token(refresh_token)
    if payload is None:
        return None
    if payload.get("type") != "refresh":
        return None
    sub = payload.get("sub")
    return int(sub) if sub else None
