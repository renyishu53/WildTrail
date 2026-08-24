"""
山野智行 (Shanye Zhixing) - FastAPI Application
户外徒步信息平台 - 主入口
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
import hashlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings

logger = logging.getLogger(__name__)

# 北京时间 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))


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

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE hiking_buddies ADD COLUMN views INT DEFAULT 0"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE buddy_applications ADD COLUMN experience TEXT"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE buddy_applications ADD COLUMN equipment TEXT"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE buddy_applications ADD COLUMN phone VARCHAR(20) DEFAULT ''"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE comments ADD COLUMN parent_id INT NULL"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE comments ADD COLUMN likes INT DEFAULT 0"))
    except Exception:
        pass

    try:
        from sqlalchemy import text
        from models import engine

        with engine.begin() as conn:
            conn.execute(text(
                "CREATE TABLE IF NOT EXISTS private_messages ("
                "id INT PRIMARY KEY AUTO_INCREMENT,"
                "sender_id INT NOT NULL,"
                "receiver_id INT NOT NULL,"
                "content TEXT NOT NULL,"
                "is_read BOOLEAN NOT NULL DEFAULT FALSE,"
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                "INDEX ix_private_sender (sender_id),"
                "INDEX ix_private_receiver (receiver_id),"
                "INDEX ix_private_read (is_read)"
                ")"
            ))
    except Exception:
        pass


async def _scan_expired_orders() -> None:
    """后台任务：每60秒扫描一次，将超过30分钟未支付的订单标记为超时"""
    from models import SessionLocal
    from models.order import Order, OrderStatus
    from models.user import User, UserRole
    from services.redis_service import remove_order_ttl
    from services.notification_service import (
        create_order_status_notification,
        create_admin_order_notification,
        notify_sellers_for_order,
    )
    from services.order_stock_service import restore_order_stock

    while True:
        await asyncio.sleep(60)
        db = SessionLocal()
        try:
            cutoff = datetime.utcnow() - timedelta(minutes=30)
            expired_orders = (
                db.query(Order)
                .filter(
                    Order.status == OrderStatus.PENDING_PAY,
                    Order.created_at < cutoff,
                )
                .all()
            )

            if not expired_orders:
                continue

            admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
            admin_ids = [u.id for u in admin_users]

            for order in expired_orders:
                restore_order_stock(db, order)
                order.status = OrderStatus.TIMEOUT
                remove_order_ttl(order.id)

                # 通知用户
                try:
                    create_order_status_notification(
                        db=db,
                        user_id=order.user_id,
                        order_id=order.id,
                        status=OrderStatus.TIMEOUT.value,
                        title="订单支付超时",
                        content=f"您的订单 #{order.id} 已超过30分钟未支付，系统已自动取消。",
                    )
                except Exception as e:
                    logger.warning(f"发送用户超时通知失败 order={order.id}: {e}")

                # 通知管理员
                if admin_ids:
                    try:
                        create_admin_order_notification(
                            db=db,
                            admin_user_ids=admin_ids,
                            order_id=order.id,
                            status=OrderStatus.TIMEOUT.value,
                            title="订单支付超时",
                            content=f"订单 #{order.id} 已超过30分钟未支付，系统已自动取消。",
                        )
                    except Exception as e:
                        logger.warning(f"发送管理员超时通知失败 order={order.id}: {e}")

                # 通知二手商品卖家
                try:
                    notify_sellers_for_order(
                        db=db,
                        order=order,
                        status=OrderStatus.TIMEOUT.value,
                        title="订单支付超时",
                        content_template="您的二手商品对应的订单 #{order_id} 已超时未支付，系统已自动取消。",
                    )
                except Exception as e:
                    logger.warning(f"发送卖家超时通知失败 order={order.id}: {e}")

            db.commit()
            logger.info(f"已标记 {len(expired_orders)} 个超时订单")
        except Exception as e:
            db.rollback()
            logger.error(f"扫描超时订单异常: {e}")
        finally:
            db.close()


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
    print(f"  LLM      : {settings.LLM_BASE_URL} / model={settings.LLM_MODEL}")
    print(f"  RAG      : kb={settings.KNOWLEDGE_BASE_DIR}, store={settings.VECTOR_STORE_PATH}, top_k={settings.RAG_TOP_K}")
    print(
        f"  AI-Tools : enabled={settings.AI_TOOLS_ENABLED}, "
        f"amap_key={'已配置' if settings.AMAP_API_KEY else '未配置(高德工具降级)'}, "
        f"max_rounds={settings.AI_TOOL_MAX_ROUNDS}"
    )
    print(
        "  AliyunSMS: "
        f"ak=***{settings.ALIYUN_ACCESS_KEY_ID[-4:] if settings.ALIYUN_ACCESS_KEY_ID else 'none'}, "
        f"sk_len={len(settings.ALIYUN_ACCESS_KEY_SECRET or '')}, "
        f"sk_sha={hashlib.sha256((settings.ALIYUN_ACCESS_KEY_SECRET or '').encode()).hexdigest()[:12]}, "
        f"sign={settings.ALIYUN_SMS_SIGN_NAME or 'none'}, "
        f"template={settings.ALIYUN_SMS_TEMPLATE_CODE or 'none'}"
    )
    print(f"  API      : http://{settings.APP_HOST}:{settings.APP_PORT}")

    # 启动后台订单超时扫描任务
    scan_task = asyncio.create_task(_scan_expired_orders())
    print("  订单超时扫描后台任务已启动（每60秒扫描一次）")

    yield

    # 关闭后台任务
    scan_task.cancel()
    try:
        await scan_task
    except asyncio.CancelledError:
        pass

    # 释放共享异步 HTTP 客户端（AI 工具使用）
    from core.http_client import close_http_client
    await close_http_client()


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

from fastapi.responses import FileResponse, HTMLResponse
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

# 上传文件静态目录
static_dir = BACKEND_DIR / settings.STATIC_DIR
static_dir.mkdir(parents=True, exist_ok=True)
app.mount(f"/{settings.STATIC_DIR}", StaticFiles(directory=static_dir), name="static")

# 前端构建产物静态目录（用于内网穿透 / 生产部署）
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="frontend-assets")

# ─── 注册路由 ────────────────────────────────────────────────

from routers import auth, users, routes, products, secondhand, orders, payment, ai, buddy, qa, admin, notifications, uploads, messages, weather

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
app.include_router(messages.router)
app.include_router(weather.router)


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
    @app.head("/")
    async def head_index():
        return None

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
    @app.head("/")
    async def head_root():
        return None

    @app.get("/")
    async def root():
        """服务状态检查（开发模式：前端由 Vite dev server 提供）"""
        return {
            "code": 200,
            "msg": "山野智行 API 运行中",
            "version": "2.0.0",
        }
