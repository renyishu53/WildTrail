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
from utils.response import success, error, paginate, to_beijing_time, unique_by_id, unique_by_fields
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
        Product.status == ProductStatus.LISTED,
    )
    if category:
        query = query.filter(Product.category == category)
    if condition:
        query = query.filter(Product.condition == condition)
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
            "condition": prod.condition.value if prod.condition and hasattr(prod.condition, "value") else prod.condition,
            "seller_id": prod.seller_id,
            "status": prod.status.value if hasattr(prod.status, "value") else prod.status,
            "created_at": to_beijing_time(prod.created_at),
        }
        haystack = f"{item.get('name') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_fields(unique_by_id(items), ("name", "category", "price", "condition"))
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
        status=ProductStatus.PENDING,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)

    return success({"id": prod.id}, "发布成功，等待审核")


@router.get("/my")
def my_secondhand(
    request: Request,
    db: Session = Depends(get_db),
    status: str = Query(default=""),
):
    """我的二手物品列表"""
    q = db.query(Product).filter(
        Product.seller_id == request.state.user_id,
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
