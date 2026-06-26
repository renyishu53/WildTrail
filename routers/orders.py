"""
购物车 & 订单路由
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Request, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from models import get_db
from models.order import Order, OrderItem, OrderStatus
from models.product import Product, ProductStatus
from models.user import User, UserRole
from utils.response import success, error
from services.redis_service import (
    get_cart,
    save_cart,
    clear_cart as redis_clear_cart,
    set_order_ttl,
    check_order_expired,
)
from services.notification_service import (
    create_order_status_notification,
    create_admin_order_notification
)

# 北京时间 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))

def to_beijing_time(dt: datetime) -> str:
    """将 UTC 时间转换为北京时间字符串"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    bj_dt = dt.astimezone(BEIJING_TZ)
    return bj_dt.strftime("%Y-%m-%d %H:%M:%S")

router = APIRouter(tags=["购物车 & 订单"])


# ─── 请求体模型 ───────────────────────────────────────────

class CartItemBody(BaseModel):
    product_id: int
    quantity: int = 1


class CartUpdateBody(BaseModel):
    quantity: int


# ─── 购物车接口 ───────────────────────────────────────────

@router.get("/api/cart")
def cart_list(request: Request):
    """获取我的购物车"""
    items = get_cart(request.state.user_id)
    return success(items)


@router.post("/api/cart")
def cart_add(body: CartItemBody, request: Request, db: Session = Depends(get_db)):
    """添加商品到购物车（已存在则合并数量）"""
    # 从数据库查询商品信息
    product = db.query(Product).filter(Product.id == body.product_id).first()
    if not product:
        return error(404, "商品不存在")
    if product.status not in (ProductStatus.LISTED,):
        return error(400, "商品已下架")
    if (product.stock or 0) <= 0:
        return error(400, "商品库存不足")

    items = get_cart(request.state.user_id)

    # 检查是否已存在
    for item in items:
        if item["product_id"] == body.product_id:
            item["quantity"] += body.quantity
            save_cart(request.state.user_id, items)
            return success(items, "已更新购物车数量")

    items.append({
        "product_id": product.id,
        "name": product.name,
        "image": product.images or "",
        "price": float(product.price),
        "quantity": body.quantity,
    })
    save_cart(request.state.user_id, items)
    return success(items, "已添加到购物车")


@router.put("/api/cart/{product_id}")
def cart_update(product_id: int, body: CartUpdateBody, request: Request):
    """更新购物车商品数量（quantity<=0则删除）"""
    items = get_cart(request.state.user_id)

    if body.quantity <= 0:
        items = [i for i in items if i["product_id"] != product_id]
    else:
        found = False
        for item in items:
            if item["product_id"] == product_id:
                item["quantity"] = body.quantity
                found = True
                break
        if not found:
            return error(404, "购物车中无此商品")

    save_cart(request.state.user_id, items)
    return success(items, "已更新")


@router.delete("/api/cart/{product_id}")
def cart_remove(product_id: int, request: Request):
    """从购物车中移除商品"""
    items = get_cart(request.state.user_id)
    items = [i for i in items if i["product_id"] != product_id]
    save_cart(request.state.user_id, items)
    return success(items, "已移除")


@router.post("/api/cart/clear")
def cart_clear(request: Request):
    """清空购物车"""
    redis_clear_cart(request.state.user_id)
    return success(msg="购物车已清空")


# ─── 订单接口 ─────────────────────────────────────────────

@router.post("/api/orders")
def create_order(request: Request, db: Session = Depends(get_db)):
    """从购物车创建订单"""
    items = get_cart(request.state.user_id)
    if not items:
        return error(400, "购物车为空")

    # 计算总金额
    total_amount = sum(item["price"] * item["quantity"] for item in items)

    # 创建订单
    order = Order(
        user_id=request.state.user_id,
        total_amount=total_amount,
        status=OrderStatus.PENDING_PAY,
    )
    db.add(order)
    db.flush()  # 获取order.id

    for item in items:
        order_item = OrderItem(
            order_id=order.id,
            product_id=item["product_id"],
            product_name=item["name"],
            product_image=item.get("image", ""),
            price=item["price"],
            quantity=item["quantity"],
        )
        db.add(order_item)

    db.commit()
    db.refresh(order)

    # 清空购物车
    redis_clear_cart(request.state.user_id)

    # 设置30分钟支付过期
    set_order_ttl(order.id, ttl=1800)

    return success({
        "id": order.id,
        "order_no": order.id,
        "total_amount": order.total_amount,
        "status": order.status.value if hasattr(order.status, 'value') else order.status,
        "items": [
            {
                "product_id": oi.product_id,
                "product_name": oi.product_name,
                "product_image": oi.product_image,
                "price": oi.price,
                "quantity": oi.quantity,
            }
            for oi in order.items
        ],
        "created_at": to_beijing_time(order.created_at),
    }, "订单创建成功")


@router.get("/api/orders")
def list_orders(
    request: Request,
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int = 10,
    status: str = None,
):
    """我的订单列表"""
    q = db.query(Order).filter(Order.user_id == request.state.user_id)
    if status:
        q = q.filter(Order.status == status)
    total = q.count()
    orders = q.order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return success({
        "list": [
            {
                "id": o.id,
                "order_no": o.id,
                "total_amount": o.total_amount,
                "status": o.status.value if hasattr(o.status, 'value') else o.status,
                "created_at": to_beijing_time(o.created_at),
                "items_count": len(o.items),
                "items_summary": "、".join([f"{oi.product_name} x{oi.quantity}" for oi in o.items[:3]]),
            }
            for o in orders
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    })


@router.put("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, request: Request, db: Session = Depends(get_db)):
    """Cancel a pending order and notify the user/admins."""
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == request.state.user_id,
    ).first()
    if not order:
        return error(404, "?????")
    if order.status != OrderStatus.PENDING_PAY:
        return error(400, "???????????")

    order.status = OrderStatus.CANCELLED
    db.commit()
    db.refresh(order)

    _notify_order_change(
        db=db,
        order=order,
        status=order.status.value,
        user_title="订单已取消",
        user_content=f"您的订单 #{order.id} 已取消。",
        admin_title="订单已取消",
        admin_content=f"订单 #{order.id} 已由用户取消。",
    )

    return success({"id": order.id, "status": order.status.value}, "?????")


@router.get("/api/orders/{order_id}")
def get_order(order_id: str, request: Request, db: Session = Depends(get_db)):
    """订单详情"""
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == request.state.user_id,
    ).first()
    if not order:
        return error(404, "订单不存在")

    return success({
        "id": order.id,
        "order_no": order.id,
        "total_amount": order.total_amount,
        "status": order.status.value if hasattr(order.status, 'value') else order.status,
        "payment_time": to_beijing_time(order.payment_time),
        "alipay_trade_no": order.alipay_trade_no,
        "items": [
            {
                "id": oi.id,
                "product_id": oi.product_id,
                "product_name": oi.product_name,
                "product_image": oi.product_image,
                "price": oi.price,
                "quantity": oi.quantity,
            }
            for oi in order.items
        ],
        "created_at": to_beijing_time(order.created_at),
    })
