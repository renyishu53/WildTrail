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
    create_admin_order_notification,
    notify_sellers_for_order,
)
from services.order_stock_service import reserve_product_stock, restore_order_stock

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


class OrderCreateBody(BaseModel):
    product_ids: list[int] | None = None


def _first_image(images: str | list | None) -> str:
    if not images:
        return ""
    if isinstance(images, list):
        return str(images[0]).strip() if images else ""
    return str(images).split(",")[0].strip()


# ─── 购物车接口 ───────────────────────────────────────────

@router.get("/api/cart")
def cart_list(request: Request, db: Session = Depends(get_db)):
    """获取我的购物车"""
    items = get_cart(request.state.user_id)
    changed = False
    filtered_items = []
    for item in items:
        product_id = item.get("product_id") or item.get("id")
        if not product_id:
            continue
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            continue
        # 过滤掉自己发布的二手商品
        if product.is_secondhand and product.seller_id == request.state.user_id:
            changed = True
            continue
        next_image = _first_image(product.images)
        next_stock = product.stock or 0
        next_is_secondhand = bool(product.is_secondhand)
        next_sold = product.status == ProductStatus.SOLD
        if item.get("image") != next_image:
            item["image"] = next_image
            changed = True
        if item.get("stock") != next_stock:
            item["stock"] = next_stock
            changed = True
        if item.get("is_secondhand") != next_is_secondhand:
            item["is_secondhand"] = next_is_secondhand
            changed = True
        if item.get("sold") != next_sold:
            item["sold"] = next_sold
            changed = True
        filtered_items.append(item)
    if changed:
        save_cart(request.state.user_id, filtered_items)
    return success(filtered_items)


@router.post("/api/cart")
def cart_add(body: CartItemBody, request: Request, db: Session = Depends(get_db)):
    """添加商品到购物车（已存在则合并数量）"""
    if body.quantity <= 0:
        return error(400, "商品数量必须大于 0")

    # 从数据库查询商品信息
    product = db.query(Product).filter(Product.id == body.product_id).first()
    if not product:
        return error(404, "商品不存在")
    if product.status not in (ProductStatus.LISTED,):
        return error(400, "商品已下架")
    if (product.stock or 0) <= 0:
        return error(400, "商品库存不足")
    if product.is_secondhand and product.seller_id == request.state.user_id:
        return error(400, "不能添加自己发布的二手商品")

    items = get_cart(request.state.user_id)

    # 检查是否已存在
    for item in items:
        if item["product_id"] == body.product_id:
            next_quantity = item["quantity"] + body.quantity
            if next_quantity > (product.stock or 0):
                return error(400, f"商品库存不足，当前库存 {product.stock or 0} 件")
            item["quantity"] = next_quantity
            item["stock"] = product.stock or 0
            item["image"] = _first_image(product.images)
            item["is_secondhand"] = bool(product.is_secondhand)
            save_cart(request.state.user_id, items)
            return success(items, "已更新购物车数量")

    if body.quantity > (product.stock or 0):
        return error(400, f"商品库存不足，当前库存 {product.stock or 0} 件")

    items.append({
        "product_id": product.id,
        "name": product.name,
        "image": _first_image(product.images),
        "price": float(product.price),
        "quantity": body.quantity,
        "stock": product.stock or 0,
        "is_secondhand": bool(product.is_secondhand),
    })
    save_cart(request.state.user_id, items)
    return success(items, "已添加到购物车")


@router.put("/api/cart/{product_id}")
def cart_update(product_id: int, body: CartUpdateBody, request: Request, db: Session = Depends(get_db)):
    """更新购物车商品数量（quantity<=0则删除）"""
    items = get_cart(request.state.user_id)

    if body.quantity <= 0:
        items = [i for i in items if i["product_id"] != product_id]
    else:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return error(404, "商品不存在")
        if product.status not in (ProductStatus.LISTED,):
            return error(400, "商品已下架")
        if body.quantity > (product.stock or 0):
            return error(400, f"商品库存不足，当前库存 {product.stock or 0} 件")
        found = False
        for item in items:
            if item["product_id"] == product_id:
                item["quantity"] = body.quantity
                item["stock"] = product.stock or 0
                item["image"] = _first_image(product.images)
                item["is_secondhand"] = bool(product.is_secondhand)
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
def create_order(body: OrderCreateBody | None = None, request: Request = None, db: Session = Depends(get_db)):
    """Create an order from selected cart items and reserve stock."""
    cart_items = get_cart(request.state.user_id)
    selected_ids = {int(item_id) for item_id in (body.product_ids or [])} if body and body.product_ids else set()
    items = [
        item for item in cart_items
        if not selected_ids or int(item.get("product_id") or item.get("id") or 0) in selected_ids
    ]
    if not items:
        return error(400, "购物车为空或未选择商品")

    normalized_items = []
    for item in items:
        product_id = int(item.get("product_id") or item.get("id") or 0)
        quantity = int(item.get("quantity") or 0)
        if not product_id or quantity <= 0:
            return error(400, "购物车商品数据异常")
        product = db.query(Product).filter(Product.id == product_id).with_for_update().first()
        if not product:
            return error(404, f"商品 {product_id} 不存在")
        if product.status == ProductStatus.SOLD:
            return error(400, f"商品《{product.name}》已卖出")
        if product.status not in (ProductStatus.LISTED,):
            return error(400, f"商品《{product.name}》已下架")
        if quantity > (product.stock or 0):
            return error(400, f"商品《{product.name}》库存不足，当前库存 {product.stock or 0} 件")
        # 禁止用户下单自己发布的二手商品
        if product.is_secondhand and product.seller_id == request.state.user_id:
            return error(400, f"不能购买自己发布的二手商品《{product.name}》")
        normalized_items.append((product, quantity))

    total_amount = sum(float(product.price) * quantity for product, quantity in normalized_items)

    order = Order(
        user_id=request.state.user_id,
        total_amount=total_amount,
        status=OrderStatus.PENDING_PAY,
    )
    db.add(order)
    db.flush()

    for product, quantity in normalized_items:
        reserve_product_stock(product, quantity)
        order_item = OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            product_image=_first_image(product.images),
            price=float(product.price),
            quantity=quantity,
        )
        db.add(order_item)

    db.commit()
    db.refresh(order)

    if selected_ids:
        remaining_items = [
            item for item in get_cart(request.state.user_id)
            if int(item.get("product_id") or item.get("id") or 0) not in selected_ids
        ]
        save_cart(request.state.user_id, remaining_items)
    else:
        redis_clear_cart(request.state.user_id)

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

    restore_order_stock(db, order)
    order.status = OrderStatus.CANCELLED
    db.commit()
    db.refresh(order)

    # 通知买家
    try:
        create_order_status_notification(
            db=db,
            user_id=order.user_id,
            order_id=order.id,
            status=order.status.value,
            title="订单已取消",
            content=f"您的订单 #{order.id} 已取消。",
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送用户取消通知失败: {e}")

    # 通知管理员
    try:
        admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
        admin_ids = [u.id for u in admin_users]
        if admin_ids:
            create_admin_order_notification(
                db=db,
                admin_user_ids=admin_ids,
                order_id=order.id,
                status=order.status.value,
                title="订单已取消",
                content=f"订单 #{order.id} 已由用户取消。",
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送管理员取消通知失败: {e}")

    # 通知二手商品卖家
    try:
        notify_sellers_for_order(
            db=db,
            order=order,
            status=order.status.value,
            title="订单已取消",
            content_template="您的二手商品对应的订单 #{order_id} 已被买家取消。",
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"发送卖家取消通知失败: {e}")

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


@router.delete("/{order_id}")
def delete_order(order_id: str, request: Request, db: Session = Depends(get_db)):
    """删除订单（仅可删除已取消/已超时/已支付的订单）"""
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == request.state.user_id,
    ).first()
    if not order:
        return error(404, "订单不存在")

    if order.status == OrderStatus.PENDING_PAY:
        return error(400, "待支付订单请先取消后再删除")

    # 删除订单项
    from models.order import OrderItem
    db.query(OrderItem).filter(OrderItem.order_id == order.id).delete(synchronize_session=False)
    db.delete(order)
    db.commit()

    return success(msg="订单已删除")
