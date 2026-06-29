"""
二手装备路由 - 搜索、发布、我的二手、详情
"""
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from pydantic import BaseModel
from typing import Literal
from sqlalchemy.orm import Session

from models import get_db
from models.product import Product, ProductStatus
from models.user import User, UserRole
from utils.response import success, error, paginate, to_beijing_time, unique_by_id
from services.es_service import search as es_search
from services.notification_service import create_admin_secondhand_review_notification
from elasticsearch import ApiError

router = APIRouter(prefix="/api/secondhand", tags=["二手装备"])


def _split_images(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


# ─── 请求体模型 ───────────────────────────────────────────

class SecondhandCreateBody(BaseModel):
    name: str
    category: str
    price: float
    stock: int = 1
    images: str | list[str] = ""
    description: str = ""
    condition: Literal["like_new", "good", "fair", "worn"] = "good"


# ─── 接口 ─────────────────────────────────────────────────

@router.get("")
def search_secondhand(
    keyword: str = Query(default=""),
    category: str = Query(default=""),
    condition: str = Query(default=""),
    min_price: float = Query(default=None),
    max_price: float = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Search listed secondhand products from DB with stable de-duplication."""
    query = db.query(Product).filter(
        Product.is_secondhand == True,
        Product.status.in_([ProductStatus.LISTED, ProductStatus.SOLD]),
    )
    if category:
        query = query.filter(Product.category == category)
    if condition:
        query = query.filter(Product.condition == condition)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    rows = query.order_by(
        Product.status == ProductStatus.SOLD,  # False (LISTED) before True (SOLD)
        Product.created_at.desc(),
        Product.id.desc(),
    ).all()
    keyword_text = keyword.strip().lower()
    items = []
    for prod in rows:
        images = _split_images(prod.images)
        item = {
            "id": prod.id,
            "name": prod.name,
            "category": prod.category.value if hasattr(prod.category, "value") else prod.category,
            "price": prod.price,
            "stock": prod.stock,
            "images": images,
            "image": images[0] if images else "",
            "description": prod.description,
            "is_secondhand": prod.is_secondhand,
            "condition": prod.condition.value if prod.condition and hasattr(prod.condition, "value") else prod.condition,
            "seller_id": prod.seller_id,
            "status": prod.status.value if hasattr(prod.status, "value") else prod.status,
            "created_at": to_beijing_time(prod.created_at),
        }
        haystack = f"{item.get('name') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_id(items)
    total = len(items)
    start_idx = (page - 1) * page_size
    return paginate(items[start_idx:start_idx + page_size], total, page, page_size)


@router.post("")
@router.post("/")
def create_secondhand(
    body: SecondhandCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """发布二手装备（待审核）"""
    # 管理员发布直接上架，无需审核
    user = db.query(User).filter(User.id == request.state.user_id).first()
    is_admin = user and user.role == UserRole.ADMIN

    prod = Product(
        name=body.name,
        category=body.category,
        price=body.price,
        stock=body.stock,
        images=",".join(body.images) if isinstance(body.images, list) else body.images,
        description=body.description,
        is_secondhand=True,
        condition=body.condition,
        seller_id=request.state.user_id,
        status=ProductStatus.LISTED if is_admin else ProductStatus.PENDING,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)

    # 同步ES
    if is_admin:
        try:
            from routers.products import _sync_product_to_es
            _sync_product_to_es(prod)
        except Exception:
            pass

    if not is_admin:
        # 通知管理员
        try:
            admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
            admin_ids = [u.id for u in admin_users]
            seller = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
            if admin_ids:
                create_admin_secondhand_review_notification(
                    db=db,
                    admin_user_ids=admin_ids,
                    product_id=prod.id,
                    title="新的二手商品待审核",
                    content=f"用户「{seller}」发布了二手商品「{prod.name}」，请审核。",
                )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"发送管理员审核通知失败: {e}")

    return success({"id": prod.id}, "发布成功，等待管理员审核" if not is_admin else "发布成功")


@router.get("/my")
def my_secondhand(
    request: Request,
    db: Session = Depends(get_db),
    status: str = Query(default=""),
):
    """我的二手物品列表"""
    user_id = getattr(request.state, 'user_id', None)
    if not user_id:
        return error(401, "请先登录")

    q = db.query(Product).filter(
        Product.seller_id == user_id,
        Product.is_secondhand == True,
    )
    if status:
        q = q.filter(Product.status == status)

    items = q.order_by(Product.created_at.desc()).all()
    return success([
        {
            "id": p.id,
            "name": p.name,
            "category": p.category.value if hasattr(p.category, 'value') else p.category,
            "price": p.price,
            "stock": p.stock,
            "images": _split_images(p.images),
            "description": p.description,
            "condition": p.condition.value if p.condition and hasattr(p.condition, 'value') else None,
            "status": p.status.value if hasattr(p.status, 'value') else p.status,
            "created_at": to_beijing_time(p.created_at),
        }
        for p in items
    ])


@router.get("/{product_id}")
def get_secondhand(product_id: int, db: Session = Depends(get_db)):
    """获取二手装备详情"""
    prod = db.query(Product).filter(
        Product.id == product_id,
        Product.is_secondhand == True,
    ).first()
    if not prod:
        return error(404, "商品不存在")

    seller = db.query(User).filter(User.id == prod.seller_id).first()
    images = _split_images(prod.images)
    return success({
        "id": prod.id,
        "name": prod.name,
        "category": prod.category.value if hasattr(prod.category, 'value') else prod.category,
        "price": prod.price,
        "stock": prod.stock,
        "images": images,
        "image": images[0] if images else "",
        "description": prod.description,
        "is_secondhand": prod.is_secondhand,
        "condition": prod.condition.value if prod.condition and hasattr(prod.condition, 'value') else None,
        "seller_id": prod.seller_id,
        "seller_name": seller.username if seller else "",
        "seller_avatar": seller.avatar if seller else "",
        "status": prod.status.value if hasattr(prod.status, 'value') else prod.status,
        "is_bundle": prod.is_bundle,
        "bundle_items": prod.bundle_items,
        "created_at": to_beijing_time(prod.created_at),
    })


class SecondhandUpdateBody(BaseModel):
    name: str = None
    category: str = None
    price: float = None
    stock: int = None
    images: str | list[str] = None
    description: str = None
    condition: Literal["like_new", "good", "fair", "worn"] = None


@router.put("/{product_id}")
def update_secondhand(
    product_id: int,
    body: SecondhandUpdateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """编辑二手装备（提交后重新审核）"""
    prod = db.query(Product).filter(
        Product.id == product_id,
        Product.is_secondhand == True,
        Product.seller_id == request.state.user_id,
    ).first()
    if not prod:
        return error(404, "商品不存在或无权操作")

    if body.name is not None:
        prod.name = body.name
    if body.category is not None:
        prod.category = body.category
    if body.price is not None:
        prod.price = body.price
    if body.stock is not None:
        prod.stock = body.stock
    if body.images is not None:
        prod.images = ",".join(body.images) if isinstance(body.images, list) else body.images
    if body.description is not None:
        prod.description = body.description
    if body.condition is not None:
        prod.condition = body.condition

    # 重新提交审核
    prod.status = ProductStatus.PENDING
    prod.audit_reason = ""

    db.commit()
    db.refresh(prod)

    # 通知管理员有新的审核请求
    try:
        admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
        admin_ids = [u.id for u in admin_users]
        seller = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
        if admin_ids:
            create_admin_secondhand_review_notification(
                db=db,
                admin_user_ids=admin_ids,
                product_id=prod.id,
                title="二手商品重新编辑，待审核",
                content=f"用户「{seller}」重新编辑了二手商品「{prod.name}」，请审核。",
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送管理员审核通知失败: {e}")

    return success({
        "id": prod.id,
        "name": prod.name,
        "status": prod.status.value,
    }, "编辑成功，等待审核")


@router.put("/{product_id}/status")
def toggle_secondhand_status(
    product_id: int,
    request: Request,
    db: Session = Depends(get_db),
    status: str = Query(...),
):
    """下架/上架二手商品（发布者或管理员），非管理员重新上架需审核"""
    prod = db.query(Product).filter(
        Product.id == product_id,
        Product.is_secondhand == True,
    ).first()
    if not prod:
        return error(404, "商品不存在")

    # 验证权限
    is_admin = False
    if prod.seller_id != request.state.user_id:
        user = db.query(User).filter(User.id == request.state.user_id).first()
        if not user or user.role != UserRole.ADMIN:
            return error(403, "无权操作")
        is_admin = True

    if status == "delisted":
        prod.status = ProductStatus.DELISTED
        db.commit()
        try:
            from routers.products import _sync_product_to_es
            _sync_product_to_es(prod)
        except Exception:
            pass
        return success(msg="已下架")

    elif status == "listed":
        if is_admin:
            prod.status = ProductStatus.LISTED
            db.commit()
            try:
                from routers.products import _sync_product_to_es
                _sync_product_to_es(prod)
            except Exception:
                pass
            return success(msg="已上架")
        else:
            # 非管理员重新上架需要审核
            prod.status = ProductStatus.PENDING
            prod.audit_reason = ""
            db.commit()
            try:
                from routers.products import _sync_product_to_es
                _sync_product_to_es(prod)
            except Exception:
                pass
            try:
                admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
                admin_ids = [u.id for u in admin_users]
                seller = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
                if admin_ids:
                    create_admin_secondhand_review_notification(
                        db=db,
                        admin_user_ids=admin_ids,
                        product_id=prod.id,
                        title="二手商品重新上架待审核",
                        content=f"用户「{seller}」重新上架了二手商品「{prod.name}」，请审核。",
                    )
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"发送管理员审核通知失败: {e}")
            return success(msg="已提交重新上架申请，等待审核")

    else:
        return error(400, "无效状态值，可选: delisted/listed")
