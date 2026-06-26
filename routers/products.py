"""
全新装备路由 - 搜索、详情、状态管理（管理员）
"""
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from sqlalchemy.orm import Session

from models import get_db
from models.product import Product, ProductStatus
from models.user import User, UserRole
from utils.response import success, error, paginate, to_beijing_time, unique_by_id, unique_by_fields
from services.es_service import search as es_search, sync_document, delete_document
from services.notification_service import (
    create_secondhand_review_notification,
    create_admin_secondhand_review_notification
)
from elasticsearch import ApiError

router = APIRouter(prefix="/api/products", tags=["全新装备"])


def _split_images(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


# ─── ES同步辅助 ───────────────────────────────────────────

def _sync_product_to_es(prod: Product) -> None:
    """同步商品到ES"""
    doc = {
        "id": prod.id,
        "name": prod.name,
        "category": prod.category.value if hasattr(prod.category, 'value') else prod.category,
        "price": prod.price,
        "stock": prod.stock,
        "images": prod.images,
        "description": prod.description,
        "is_secondhand": prod.is_secondhand,
        "condition": prod.condition.value if prod.condition and hasattr(prod.condition, 'value') else None,
        "seller_id": prod.seller_id,
        "status": prod.status.value if hasattr(prod.status, 'value') else prod.status,
        "is_bundle": prod.is_bundle,
        "created_at": to_beijing_time(prod.created_at),
        "updated_at": to_beijing_time(prod.updated_at),
    }
    if prod.status == ProductStatus.LISTED:
        sync_document("products", prod.id, doc)
    else:
        delete_document("products", prod.id)


# ─── 接口 ─────────────────────────────────────────────────

@router.get("")
def search_products(
    keyword: str = Query(default=""),
    category: str = Query(default=""),
    min_price: float = Query(default=None),
    max_price: float = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Search listed non-secondhand products from DB with stable de-duplication."""
    query = db.query(Product).filter(
        Product.is_secondhand == False,
        Product.status == ProductStatus.LISTED,
    )
    if category:
        query = query.filter(Product.category == category)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    rows = query.order_by(Product.created_at.desc(), Product.id.desc()).all()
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
            "status": prod.status.value if hasattr(prod.status, "value") else prod.status,
            "created_at": to_beijing_time(prod.created_at),
        }
        haystack = f"{item.get('name') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_fields(unique_by_id(items), ("name", "category", "price", "is_secondhand"))
    total = len(items)
    start_idx = (page - 1) * page_size
    return paginate(items[start_idx:start_idx + page_size], total, page, page_size)

@router.get("/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    """获取商品详情"""
    prod = db.query(Product).filter(Product.id == product_id).first()
    if not prod:
        return error(404, "商品不存在")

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
        "status": prod.status.value if hasattr(prod.status, 'value') else prod.status,
        "is_bundle": prod.is_bundle,
        "bundle_items": prod.bundle_items,
        "created_at": to_beijing_time(prod.created_at),
    })


@router.put("/{product_id}/status")
def update_product_status(
    product_id: int,
    request: Request,
    status: str = Query(...),
    db: Session = Depends(get_db),
):
    """管理员切换商品状态"""
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user or user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="仅管理员可操作")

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
        return error(400, f"无效的状态值: {status}")

    prod.status = new_status
    db.commit()
    db.refresh(prod)

    try:
        _sync_product_to_es(prod)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"ES 同步失败（不影响状态更新）: {e}")

    return success({"id": prod.id, "status": status}, "状态更新成功")
