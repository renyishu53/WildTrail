"""
山野智行 (Shanye Zhixing) - FastAPI Application
户外徒步信息平台 - 主入口
"""
from contextlib import asynccontextmanager
import hashlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings


def _sync_runtime_schema() -> None:
    """Apply small backward-compatible schema updates for existing dev databases."""
    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE hiking_buddies ADD COLUMN likes INT DEFAULT 0"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE favorites MODIFY target_type "
                "ENUM('route','product','qa','buddy','secondhand') NOT NULL"
            ))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE routes ADD COLUMN images TEXT"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE notifications MODIFY type VARCHAR(50) NOT NULL"))
            conn.execute(text("ALTER TABLE notifications MODIFY target_type VARCHAR(50) NULL"))
            conn.execute(text("ALTER TABLE notifications MODIFY recipient_role VARCHAR(20) NOT NULL"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text(
                "CREATE TABLE IF NOT EXISTS content_likes ("
                "id INT PRIMARY KEY AUTO_INCREMENT,"
                "user_id INT NOT NULL,"
                "target_type VARCHAR(30) NOT NULL,"
                "target_id INT NOT NULL,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "UNIQUE KEY uq_content_like (user_id, target_type, target_id)"
                ")"
            ))
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    _sync_runtime_schema()
    """应用生命周期 - 启动时打印配置信息"""
    print(f"  山野智行启动 [{settings.ENV}]")
    print(f"  DEBUG    : {settings.DEBUG}")
    print(f"  MySQL    : {settings.MYSQL_HOST}:{settings.MYSQL_PORT}/{settings.MYSQL_DATABASE}")
    print(f"  Redis    : {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    print(f"  ES       : {settings.ES_HOST}:{settings.ES_PORT}")
    print(f"  Dify     : {settings.DIFY_BASE_URL}")
    print(
        "  AliyunSMS: "
        f"ak=***{settings.ALIYUN_ACCESS_KEY_ID[-4:] if settings.ALIYUN_ACCESS_KEY_ID else 'none'}, "
        f"sk_len={len(settings.ALIYUN_ACCESS_KEY_SECRET or '')}, "
        f"sk_sha={hashlib.sha256((settings.ALIYUN_ACCESS_KEY_SECRET or '').encode()).hexdigest()[:12]}, "
        f"sign={settings.ALIYUN_SMS_SIGN_NAME or 'none'}, "
        f"template={settings.ALIYUN_SMS_TEMPLATE_CODE or 'none'}"
    )
    print(f"  API      : http://{settings.APP_HOST}:{settings.APP_PORT}")
    yield


app = FastAPI(
    title="山野智行 API",
    description="一站式PC端户外出行Web平台 - 路线分享、装备交易、组队出行、AI助手",
    version="2.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None,
    lifespan=lifespan,
)


# ─── CORS 中间件 ─────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── JWT 中间件 ──────────────────────────────────────────────

from middleware.jwt_middleware import JWTMiddleware
app.add_middleware(JWTMiddleware)

# ─── 静态文件挂载 ────────────────────────────────────────────

import os
from fastapi.responses import FileResponse, HTMLResponse
from pathlib import Path

# 上传文件静态目录
static_dir = Path(__file__).resolve().parent / settings.STATIC_DIR
static_dir.mkdir(parents=True, exist_ok=True)
app.mount(f"/{settings.STATIC_DIR}", StaticFiles(directory=static_dir), name="static")

# 前端构建产物静态目录（用于内网穿透 / 生产部署）
FRONTEND_DIST = Path(__file__).parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="frontend-assets")

# ─── 注册路由 ────────────────────────────────────────────────

from routers import auth, users, routes, products, secondhand, orders, payment, ai, buddy, qa, admin, notifications, uploads

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(routes.router)
app.include_router(products.router)
app.include_router(secondhand.router)
app.include_router(orders.router)
app.include_router(payment.router)
app.include_router(ai.router)
app.include_router(buddy.router)
app.include_router(qa.router)
app.include_router(admin.router)
app.include_router(notifications.router)
app.include_router(uploads.router)


# ─── 根路径 / SPA 回退 ───────────────────────────────────────

@app.get("/api/health")
async def health():
    """服务状态检查"""
    return {
        "code": 200,
        "msg": "山野智行 API 运行中",
        "version": "2.0.0",
    }

# 前端页面：根路径返回 index.html
if FRONTEND_DIST.exists():
    @app.get("/")
    async def serve_index():
        return FileResponse(FRONTEND_DIST / "index.html", media_type="text/html")

    # SPA 回退：所有非 API / 非静态文件的路径都返回 index.html
    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        # 静态文件直接返回
        file_path = FRONTEND_DIST / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        # 其他路径返回 index.html（Vue Router 处理）
        return FileResponse(FRONTEND_DIST / "index.html", media_type="text/html")
else:
    @app.get("/")
    async def root():
        """服务状态检查（开发模式：前端由 Vite dev server 提供）"""
        return {
            "code": 200,
            "msg": "山野智行 API 运行中",
            "version": "2.0.0",
        }
