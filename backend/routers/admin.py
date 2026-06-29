"""
管理后台路由 - 仪表盘、审核、管理
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from models import get_db
from models.user import User, UserRole, UserStatus
from models.route import HikingRoute, RouteStatus
from models.product import Product, ProductStatus
from models.order import Order, OrderStatus
from models.buddy import HikingBuddy, BuddyStatus
from models.qa import QA, QAStatus
from models.favorite import Comment
from utils.response import success, error, paginate, to_beijing_time
from services.redis_service import cache_hotspot, get_hotspot
from services.es_service import create_all_indexes, sync_document
from services.notification_service import (
    create_post_review_notification,
    create_secondhand_review_notification,
)

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


# ─── 管理员鉴权辅助 ───────────────────────────────────────

def _check_admin(request: Request, db: Session) -> User:
    """验证管理员身份"""
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="仅管理员可操作")
    return user


# ─── 枚举值转字符串辅助 ───────────────────────────────────

def _enum_str(val):
    return val.value if hasattr(val, 'value') else val


def _split_images(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _join_images(value) -> str:
    if isinstance(value, list):
        return ",".join(str(item).strip() for item in value if str(item).strip())
    return value or ""


def _clear_admin_dashboard_cache() -> None:
    try:
        from services.redis_service import get_redis
        get_redis().delete("hotspot:admin_dashboard")
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Clear admin dashboard cache failed: {e}")


# ─── 仪表盘 ───────────────────────────────────────────────

@router.get("/dashboard")
def dashboard(request: Request, db: Session = Depends(get_db)):
    """管理后台仪表盘数据（缓存5分钟）"""
    _check_admin(request, db)

    # 尝试从缓存获取
    cached = get_hotspot("admin_dashboard")
    if cached:
        return success(cached)

    data = {
        "users": db.query(func.count(User.id)).scalar(),
        "routes_published": db.query(func.count(HikingRoute.id)).filter(
            HikingRoute.status == RouteStatus.PUBLISHED
        ).scalar(),
        "products_listed": db.query(func.count(Product.id)).filter(
            Product.status == ProductStatus.LISTED
        ).scalar(),
        "secondhand_listed": db.query(func.count(Product.id)).filter(
            Product.is_secondhand == True,
            Product.status == ProductStatus.LISTED,
        ).scalar(),
        "buddy_recruiting": db.query(func.count(HikingBuddy.id)).filter(
            HikingBuddy.status == BuddyStatus.RECRUITING
        ).scalar(),
        "qa_published": db.query(func.count(QA.id)).filter(
            QA.status == QAStatus.PUBLISHED
        ).scalar(),
        "orders_paid": db.query(func.count(Order.id)).filter(
            Order.status == OrderStatus.PAID
        ).scalar(),
        "pending_routes": db.query(func.count(HikingRoute.id)).filter(
            HikingRoute.status == RouteStatus.PENDING
        ).scalar(),
        "pending_secondhand": db.query(func.count(Product.id)).filter(
            Product.is_secondhand == True,
            Product.status == ProductStatus.PENDING,
        ).scalar(),
        "pending_qa": db.query(func.count(QA.id)).filter(
            QA.status == QAStatus.PENDING
        ).scalar(),
        "pending_buddies": db.query(func.count(HikingBuddy.id)).filter(
            HikingBuddy.status == BuddyStatus.PENDING
        ).scalar(),
    }

    cache_hotspot("admin_dashboard", data, ttl=300)
    return success(data)


# ─── 路线审核 ─────────────────────────────────────────────

@router.get("/routes")
def list_admin_routes(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str = Query(default=""),
    keyword: str = Query(default=""),
):
    """管理员查看所有路线列表"""
    _check_admin(request, db)
    q = db.query(HikingRoute)

    if keyword:
        q = q.filter(HikingRoute.title.contains(keyword))

    if status:
        q = q.filter(HikingRoute.status == status)

    total = q.count()
    routes = q.order_by(HikingRoute.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    # 获取发布者信息
    publisher_ids = [r.publisher_id for r in routes]
    users = db.query(User.id, User.username).filter(User.id.in_(publisher_ids)).all() if publisher_ids else []
    user_map = {u.id: u.username for u in users}

    return paginate([
        {
            "id": r.id,
            "title": r.title,
            "category": _enum_str(r.category),
            "region": r.region,
            "distance": r.distance,
            "difficulty": _enum_str(r.difficulty),
            "status": _enum_str(r.status),
            "publisher_id": r.publisher_id,
            "publisher_name": user_map.get(r.publisher_id, ""),
            "views": r.views or 0,
            "likes": r.likes or 0,
            "created_at": to_beijing_time(r.created_at),
        }
        for r in routes
    ], total, page, page_size)


@router.put("/routes/{route_id}/status")
def update_route_status(
    route_id: int,
    status: str = Query(...),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """管理员修改路线状态"""
    _check_admin(request, db)
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    status_map = {
        "published": RouteStatus.PUBLISHED,
        "pending": RouteStatus.PENDING,
        "rejected": RouteStatus.REJECTED,
        "offline": RouteStatus.OFFLINE,
    }
    new_status = status_map.get(status)
    if new_status is None:
        return error(400, f"无效的状态值: {status}，可选值: published/offline/pending/rejected")

    route.status = new_status
    db.commit()

    try:
        from routers.routes import _sync_route_to_es
        _sync_route_to_es(route)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"ES 同步失败: {e}")

    _clear_admin_dashboard_cache()

    return success({"id": route.id, "status": status}, "状态更新成功")


@router.get("/pending/routes")
def pending_routes(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """待审核路线列表"""
    _check_admin(request, db)
    q = db.query(HikingRoute).filter(HikingRoute.status == RouteStatus.PENDING)
    total = q.count()
    routes = q.order_by(HikingRoute.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    # 获取发布者用户名
    publisher_ids = [r.publisher_id for r in routes]
    users = db.query(User.id, User.username).filter(User.id.in_(publisher_ids)).all() if publisher_ids else []
    user_map = {u.id: u.username for u in users}

    return paginate([
        {
            "id": r.id,
            "title": r.title,
            "category": _enum_str(r.category),
            "region": r.region,
            "distance": r.distance,
            "publisher_id": r.publisher_id,
            "username": user_map.get(r.publisher_id, ""),
            "created_at": to_beijing_time(r.created_at),
        }
        for r in routes
    ], total, page, page_size)


@router.put("/review/route/{route_id}")
def review_route(
    route_id: int,
    action: str = Query(...),
    reason: str = Query(default=""),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """审核路线（approve/reject）"""
    _check_admin(request, db)
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    if action == "approve":
        route.status = RouteStatus.PUBLISHED
        route.audit_reason = reason
    elif action == "reject":
        route.status = RouteStatus.REJECTED
        route.audit_reason = reason
    else:
        return error(400, "action必须为approve或reject")

    db.commit()

    # 同步ES
    try:
        from routers.routes import _sync_route_to_es
        _sync_route_to_es(route)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"同步ES失败: {e}")

    # 发送通知给发布者
    try:
        status_text = "已通过" if action == "approve" else "已驳回"
        create_post_review_notification(
            db=db,
            user_id=route.publisher_id,
            post_type="route",
            post_id=route.id,
            status=route.status.value,
            title=f"路线审核{status_text}",
            content=f"您发布的路线「{route.title}」审核{status_text}。" + (f"原因：{reason}" if reason else ""),
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送路线审核通知失败: {e}")

    # 清除缓存
    from services.redis_service import get_redis
    get_redis().delete("hotspot:admin_dashboard")

    return success(msg="审核完成")


# ─── 二手审核 ─────────────────────────────────────────────

@router.get("/pending/secondhand")
def pending_secondhand(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """待审核二手物品列表"""
    _check_admin(request, db)
    q = db.query(Product).filter(
        Product.is_secondhand == True,
        Product.status == ProductStatus.PENDING,
    )
    total = q.count()
    items = q.order_by(Product.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    # 获取卖家用户名
    seller_ids = [p.seller_id for p in items]
    users = db.query(User.id, User.username).filter(User.id.in_(seller_ids)).all() if seller_ids else []
    user_map = {u.id: u.username for u in users}

    return paginate([
        {
            "id": p.id,
            "name": p.name,
            "category": _enum_str(p.category),
            "price": p.price,
            "condition": _enum_str(p.condition) if p.condition else None,
            "seller_id": p.seller_id,
            "seller_name": user_map.get(p.seller_id, ""),
            "images": _split_images(p.images),
            "created_at": to_beijing_time(p.created_at),
        }
        for p in items
    ], total, page, page_size)


@router.put("/review/secondhand/{product_id}")
def review_secondhand(
    product_id: int,
    action: str = Query(...),
    reason: str = Query(default=""),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """审核二手物品（approve/reject）"""
    _check_admin(request, db)
    prod = db.query(Product).filter(
        Product.id == product_id,
        Product.is_secondhand == True,
    ).first()
    if not prod:
        return error(404, "商品不存在")

    if action == "approve":
        prod.status = ProductStatus.LISTED
        prod.audit_reason = reason
    elif action == "reject":
        prod.status = ProductStatus.REJECTED
        prod.audit_reason = reason
    else:
        return error(400, "action必须为approve或reject")

    db.commit()

    # 同步ES
    try:
        from routers.products import _sync_product_to_es
        _sync_product_to_es(prod)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"同步ES失败: {e}")

    # 发送通知给卖家
    try:
        status_text = "已通过" if action == "approve" else "已驳回"
        create_secondhand_review_notification(
            db=db,
            user_id=prod.seller_id,
            product_id=prod.id,
            status=prod.status.value,
            title=f"二手商品审核{status_text}",
            content=f"您发布的二手商品「{prod.name}」审核{status_text}。" + (f"原因：{reason}" if reason else ""),
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送二手商品审核通知失败: {e}")

    from services.redis_service import get_redis
    get_redis().delete("hotspot:admin_dashboard")

    return success(msg="审核完成")


# ─── QA审核 ───────────────────────────────────────────────

@router.get("/pending/qa")
def pending_qa(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """待审核QA列表"""
    _check_admin(request, db)
    q = db.query(QA).filter(QA.status == QAStatus.PENDING)
    total = q.count()
    items = q.order_by(QA.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return paginate([
        {
            "id": qa.id,
            "type": _enum_str(qa.type),
            "category": _enum_str(qa.category),
            "title": qa.title,
            "content": qa.content,
            "author_id": qa.author_id,
            "created_at": to_beijing_time(qa.created_at),
        }
        for qa in items
    ], total, page, page_size)


@router.put("/review/qa/{qa_id}")
def review_qa(
    qa_id: int,
    action: str = Query(...),
    reason: str = Query(default=""),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """审核QA（approve/reject）"""
    _check_admin(request, db)
    qa = db.query(QA).filter(QA.id == qa_id).first()
    if not qa:
        return error(404, "内容不存在")

    if action == "approve":
        qa.status = QAStatus.PUBLISHED
        qa.audit_reason = reason
    elif action == "reject":
        qa.status = QAStatus.REJECTED
        qa.audit_reason = reason
    else:
        return error(400, "action必须为approve或reject")

    db.commit()

    # 同步ES
    try:
        from routers.qa import _sync_qa_to_es
        _sync_qa_to_es(qa)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Sync QA review result to ES failed: {e}")

    # 发送通知给作者
    try:
        status_text = "已通过" if action == "approve" else "已驳回"
        create_post_review_notification(
            db=db,
            user_id=qa.author_id,
            post_type="qa",
            post_id=qa.id,
            status=qa.status.value,
            title=f"问答审核{status_text}",
            content=f"您发布的问答「{qa.title}」审核{status_text}。" + (f"原因：{reason}" if reason else ""),
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送QA审核通知失败: {e}")

    _clear_admin_dashboard_cache()

    return success(msg="审核完成")


# ─── 搭子审核 ─────────────────────────────────────────────

@router.get("/pending/buddies")
def pending_buddies(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """待审核搭子列表"""
    _check_admin(request, db)
    q = db.query(HikingBuddy).filter(HikingBuddy.status == BuddyStatus.PENDING)
    total = q.count()
    items = q.order_by(HikingBuddy.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    publisher_ids = [b.publisher_id for b in items]
    users = db.query(User.id, User.username).filter(User.id.in_(publisher_ids)).all() if publisher_ids else []
    user_map = {u.id: u.username for u in users}

    return paginate([
        {
            "id": b.id,
            "route_id": b.route_id,
            "custom_route": b.custom_route,
            "departure_date": b.departure_date.isoformat() if b.departure_date else None,
            "fitness_level": _enum_str(b.fitness_level),
            "recruit_count": b.recruit_count,
            "description": b.description,
            "publisher_id": b.publisher_id,
            "username": user_map.get(b.publisher_id, ""),
            "created_at": to_beijing_time(b.created_at),
        }
        for b in items
    ], total, page, page_size)


@router.put("/review/buddy/{buddy_id}")
def review_buddy(
    buddy_id: int,
    action: str = Query(...),
    reason: str = Query(default=""),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """审核搭子（approve/reject）"""
    _check_admin(request, db)
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子不存在")

    if action == "approve":
        buddy.status = BuddyStatus.RECRUITING
    elif action == "reject":
        buddy.status = BuddyStatus.CANCELLED
    else:
        return error(400, "action必须为approve或reject")

    db.commit()

    # 同步ES
    try:
        from routers.buddy import _sync_buddy_to_es
        _sync_buddy_to_es(buddy)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"同步搭子到ES失败: {e}")

    # 发送通知给发布者
    try:
        status_text = "已通过" if action == "approve" else "已驳回"
        create_post_review_notification(
            db=db,
            user_id=buddy.publisher_id,
            post_type="buddy",
            post_id=buddy.id,
            status=buddy.status.value,
            title=f"搭子招募审核{status_text}",
            content=f"您发布的搭子招募「{buddy.custom_route or '关联路线'}」审核{status_text}。" + (f"原因：{reason}" if reason else ""),
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送搭子审核通知失败: {e}")

    _clear_admin_dashboard_cache()

    return success(msg="审核完成")


# ── 商品状态管理 ─────────────────────────────────────────

@router.put("/products/{product_id}/status")
def toggle_product_status(
    product_id: int,
    status: str = Query(...),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """管理员切换商品状态（on→listed, off→delisted）"""
    _check_admin(request, db)
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        return error(404, "商品不存在")

    # 映射前端状态值到数据库枚举值
    status_map = {
        "on": ProductStatus.LISTED,
        "off": ProductStatus.DELISTED,
        "listed": ProductStatus.LISTED,
        "delisted": ProductStatus.DELISTED,
        "pending": ProductStatus.PENDING,
        "rejected": ProductStatus.REJECTED,
        "sold": ProductStatus.SOLD,
    }

    new_status = status_map.get(status)
    if new_status is None:
        return error(400, f"无效的状态值: {status}，可选值: on/off/listed/delisted")

    prod.status = new_status
    db.commit()
    db.refresh(prod)

    try:
        from routers.products import _sync_product_to_es
        _sync_product_to_es(prod)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"ES 同步失败（不影响状态更新）: {e}")

    return success({"id": prod.id, "status": status}, "状态更新成功")


# ─── 商品编辑 ─────────────────────────────────────────────

@router.put("/products/{product_id}")
def update_product(
    product_id: int,
    data: dict,
    request: Request = None,
    db: Session = Depends(get_db),
):
    """管理员编辑商品信息"""
    _check_admin(request, db)
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        return error(404, "商品不存在")

    from models.product import ProductCategory, ProductCondition

    # Enum 字段映射
    category_map = {c.value: c for c in ProductCategory}
    condition_map = {c.value: c for c in ProductCondition}

    # 允许编辑的字段
    editable_fields = ["name", "category", "price", "stock", "description", "images", "is_secondhand", "condition"]
    for field in editable_fields:
        if field in data:
            value = data[field]
            # Enum 字段类型转换
            if field == "category" and isinstance(value, str):
                value = category_map.get(value, prod.category)
            elif field == "condition" and isinstance(value, str):
                value = condition_map.get(value, prod.condition)
            elif field == "images":
                value = _join_images(value)
            setattr(prod, field, value)

    db.commit()

    try:
        from routers.products import _sync_product_to_es
        _sync_product_to_es(prod)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"ES 同步失败（不影响数据保存）: {e}")

    return success({"id": prod.id}, "商品信息更新成功")


# ─── 商品列表（管理端）────────────────────────────────────

@router.get("/products")
def list_admin_products(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str = Query(default=""),
    keyword: str = Query(default=""),
    is_secondhand: str = Query(default=""),
):
    """管理员查看商品列表（支持状态筛选、关键词搜索、全新/二手筛选）"""
    _check_admin(request, db)
    q = db.query(Product)

    if keyword:
        q = q.filter(Product.name.contains(keyword))

    # 全新/二手筛选
    if is_secondhand == "true":
        q = q.filter(Product.is_secondhand == True)
    elif is_secondhand == "false":
        q = q.filter(Product.is_secondhand == False)

    # 状态筛选：支持 on/off 以及原始枚举值
    status_map = {
        "on": ProductStatus.LISTED,
        "off": ProductStatus.DELISTED,
        "listed": ProductStatus.LISTED,
        "delisted": ProductStatus.DELISTED,
        "pending": ProductStatus.PENDING,
        "rejected": ProductStatus.REJECTED,
        "sold": ProductStatus.SOLD,
    }
    if status and status in status_map:
        q = q.filter(Product.status == status_map[status])

    total = q.count()
    products = q.order_by(Product.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return paginate([
        {
            "id": p.id,
            "name": p.name,
            "category": _enum_str(p.category),
            "price": p.price,
            "stock": p.stock,
            "images": _split_images(p.images),
            "image": _split_images(p.images)[0] if _split_images(p.images) else "",
            "description": p.description,
            "is_secondhand": p.is_secondhand,
            "condition": _enum_str(p.condition) if p.condition else None,
            "seller_id": p.seller_id,
            "status": "on" if p.status == ProductStatus.LISTED else ("off" if p.status == ProductStatus.DELISTED else _enum_str(p.status)),
            "created_at": to_beijing_time(p.created_at),
            "updated_at": to_beijing_time(p.updated_at),
        }
        for p in products
    ], total, page, page_size)


# ─── 用户封禁管理 ─────────────────────────────────────────

@router.get("/users")
def list_users(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str = Query(default=""),
):
    """管理员查看所有用户"""
    _check_admin(request, db)
    q = db.query(User)
    if keyword:
        q = q.filter(User.username.contains(keyword))
    total = q.count()
    users = q.order_by(User.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return paginate([
        {
            "id": u.id,
            "username": u.username,
            "phone": u.phone,
            "role": _enum_str(u.role),
            "identity": _enum_str(u.identity),
            "status": _enum_str(u.status),
            "avatar": u.avatar,
            "created_at": to_beijing_time(u.created_at),
        }
        for u in users
    ], total, page, page_size)


@router.put("/users/{user_id}/ban")
def ban_user(
    user_id: int,
    action: str = Query(...),
    request: Request = None,
    db: Session = Depends(get_db),
):
    """封禁/解封用户"""
    _check_admin(request, db)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return error(404, "用户不存在")

    if action == "ban":
        user.status = UserStatus.BANNED
    elif action == "unban":
        user.status = UserStatus.ACTIVE
    else:
        return error(400, "action必须为ban或unban")

    db.commit()

    from services.redis_service import get_redis
    get_redis().delete("hotspot:admin_dashboard")

    return success(msg="操作成功")


# ─── 评论管理 ─────────────────────────────────────────────

@router.delete("/comments/{comment_id}")
def delete_comment(
    comment_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """管理员删除评论"""
    _check_admin(request, db)
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        return error(404, "评论不存在")

    db.delete(comment)
    db.commit()

    return success(msg="评论已删除")


# ─── 订单管理 ─────────────────────────────────────────────

@router.get("/orders")
def list_all_orders(
    request: Request,
    db: Session = Depends(get_db),
    status: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """管理员查看所有订单"""
    _check_admin(request, db)
    q = db.query(Order)
    if status:
        q = q.filter(Order.status == status)

    total = q.count()
    orders = q.order_by(Order.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return paginate([
        {
            "id": o.id,
            "user_id": o.user_id,
            "total_amount": o.total_amount,
            "status": _enum_str(o.status),
            "payment_time": to_beijing_time(o.payment_time),
            "alipay_trade_no": o.alipay_trade_no,
            "created_at": to_beijing_time(o.created_at),
        }
        for o in orders
    ], total, page, page_size)


# ─── ES管理 ───────────────────────────────────────────────

@router.post("/es/sync")
def es_full_sync(request: Request, db: Session = Depends(get_db)):
    """全量同步已发布内容到ES"""
    _check_admin(request, db)

    # 同步已发布路线
    routes = db.query(HikingRoute).filter(
        HikingRoute.status == RouteStatus.PUBLISHED
    ).all()
    for r in routes:
        from routers.routes import _sync_route_to_es
        _sync_route_to_es(r)

    # 同步已上架商品
    products = db.query(Product).filter(
        Product.status == ProductStatus.LISTED
    ).all()
    for p in products:
        from routers.products import _sync_product_to_es
        _sync_product_to_es(p)

    # 同步已发布QA（非answer）
    qas = db.query(QA).filter(
        QA.status == QAStatus.PUBLISHED,
        QA.type != "answer",
    ).all()
    for q in qas:
        from routers.qa import _sync_qa_to_es
        _sync_qa_to_es(q)

    # 同步招募中搭子
    buddies = db.query(HikingBuddy).filter(
        HikingBuddy.status == BuddyStatus.RECRUITING
    ).all()
    for b in buddies:
        from routers.buddy import _sync_buddy_to_es
        _sync_buddy_to_es(b)

    return success({
        "routes": len(routes),
        "products": len(products),
        "qa": len(qas),
        "buddies": len(buddies),
    }, "全量同步完成")


@router.post("/es/rebuild")
def es_rebuild(request: Request, db: Session = Depends(get_db)):
    """重建ES索引"""
    _check_admin(request, db)
    create_all_indexes()
    return success(msg="索引重建完成")
