"""
JWT认证中间件 - 验证请求令牌并注入用户信息到request.state
"""
import jwt
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from config import settings

AUTH_WHITELIST = [
    # 认证相关端点
    "/api/auth/register",
    "/api/auth/login",
    "/api/auth/login/sms",
    "/api/auth/refresh",
    "/api/auth/logout",
    "/api/auth/sms/send",
    "/api/auth/sms/login/send",
    "/api/auth/sms/check",
    # 支付回调
    "/api/payment/callback",
    "/api/payment/result",
    # API 文档
    "/docs",
    "/openapi.json",
    "/redoc",
    # 静态文件
    f"/{settings.STATIC_DIR}/",
]

# 公开读取路径（仅GET请求免认证）
PUBLIC_READ_PREFIXES = [
    "/api/routes",
    "/api/products",
    "/api/secondhand",
    "/api/buddy",
    "/api/qa",
    "/api/weather",
    "/api/location",
]

AUTH_REQUIRED_PREFIXES = [
    "/api/buddy/my",
    "/api/qa/my",
    "/api/routes/my",
    "/api/secondhand/my",
]


def _requires_auth(path: str) -> bool:
    if any(path.startswith(p) for p in AUTH_REQUIRED_PREFIXES):
        return True
    if path.startswith("/api/buddy/") and path.endswith("/applicants"):
        return True
    return False

AUTH_WHITELIST_EXACT = [
    "/",
    "/api/health",
    "/favicon.ico",
    "/favicon.svg",
    "/icons.svg",
    "/placeholder.svg",
]

# 前端构建产物静态资源（免认证）
FRONTEND_STATIC_PREFIXES = [
    "/assets/",
]

# 前端路由路径（SPA 页面，免认证）
FRONTEND_ROUTE_PREFIXES = [
    "/products/",
    "/routes/",
    "/secondhand/",
    "/buddy/",
    "/qa/",
    "/login",
    "/register",
    "/profile",
    "/cart",
    "/orders",
    "/recommendations",
    "/admin/",
    "/payment/result",
]


def _try_inject_user(request: Request) -> None:
    """尝试从请求中解析token并注入user_id，不强制要求登录"""
    token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    else:
        token = request.query_params.get("token", "")

    if not token:
        return

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        jti = payload.get("jti", "")
        if jti:
            from services.redis_service import get_redis
            if get_redis().exists(f"blacklist:{jti}"):
                return
        request.state.user_id = int(payload.get("sub"))
        request.state.user_role = payload.get("role", "user")
        request.state.user_identity = payload.get("identity", "beginner")
        request.state.token_jti = jti
    except Exception:
        pass


class JWTMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # 白名单路径跳过认证（prefix匹配 + exact匹配）
        if any(path.startswith(w) for w in AUTH_WHITELIST) or path in AUTH_WHITELIST_EXACT:
            return await call_next(request)
        # Public GET endpoints 尝试解析token注入user_id，但不强制要求登录
        if (
            request.method == "GET"
            and any(path.startswith(p) for p in PUBLIC_READ_PREFIXES)
            and not _requires_auth(path)
        ):
            _try_inject_user(request)
            return await call_next(request)
        if any(path.startswith(p) for p in FRONTEND_STATIC_PREFIXES):
            return await call_next(request)

        # 前端 SPA 路由页面免认证（页面级路由，认证由前端 API 调用控制）
        if any(path.startswith(p) for p in FRONTEND_ROUTE_PREFIXES):
            return await call_next(request)

        # 静态文件跳过认证
        if path.startswith(f"/{settings.STATIC_DIR}/"):
            return await call_next(request)

        # 提取 Bearer token（优先Header，其次query param，兼容EventSource）
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
        else:
            # 兼容 EventSource GET 请求，从 query param 获取 token
            token = request.query_params.get("token", "")

        if not token:
            return JSONResponse(status_code=401, content={"detail": "未登录，请先登录"})

        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
            )
        except jwt.ExpiredSignatureError:
            return JSONResponse(status_code=401, content={"detail": "登录已过期，请重新登录"})
        except jwt.InvalidTokenError:
            return JSONResponse(status_code=401, content={"detail": "无效的登录凭证"})

        # 检查令牌是否已被加入黑名单（已登出）；Redis不可用时降级跳过校验
        jti = payload.get("jti", "")
        if jti:
            try:
                from services.redis_service import get_redis
                if get_redis().exists(f"blacklist:{jti}"):
                    return JSONResponse(status_code=401, content={"detail": "登录已过期，请重新登录"})
            except Exception:
                # Redis 不可用时不阻断已登录用户的正常请求
                pass

        # 注入用户信息到 request.state（sub 存为字符串，转回 int）
        request.state.user_id = int(payload.get("sub"))
        request.state.user_role = payload.get("role", "user")
        request.state.user_identity = payload.get("identity", "beginner")
        request.state.token_jti = jti

        return await call_next(request)
