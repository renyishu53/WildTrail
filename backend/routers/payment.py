"""
支付路由 - 支付宝支付创建 & 回调
"""
import logging
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from config import settings
from models import get_db
from models.order import Order, OrderStatus
from models.product import Product, ProductStatus
from models.user import User, UserRole
from utils.response import success, error
from services.payment_service import create_payment, verify_callback
from services.redis_service import (
    check_order_expired,
    remove_order_ttl,
    set_order_ttl,
)
from services.notification_service import (
    create_order_status_notification,
    create_admin_order_notification,
    notify_sellers_for_order,
)
from services.order_stock_service import restore_order_stock

# 北京时间 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))

def beijing_now():
    """获取当前北京时间"""
    return datetime.now(BEIJING_TZ).replace(tzinfo=None)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/payment", tags=["支付宝支付"])


@router.post("/pay/{order_id}")
def pay_order(order_id: str, request: Request, db: Session = Depends(get_db)):
    """创建支付宝支付"""
    # 验证订单所有权
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return error(404, "订单不存在")
    if order.user_id != request.state.user_id:
        return error(403, "无权操作此订单")

    # 检查订单状态
    if order.status != OrderStatus.PENDING_PAY:
        return error(400, "订单状态不允许支付")

    # 检查是否过期
    if check_order_expired(order.id):
        restore_order_stock(db, order)
        order.status = OrderStatus.TIMEOUT
        db.commit()
        return error(400, "订单已超时，请重新下单")

    # 刷新TTL
    set_order_ttl(order.id, ttl=1800)

    # 生成支付主题
    subject = f"山野智行-订单{order.id}"

    try:
        pay_url = create_payment(order.id, order.total_amount, subject)
    except Exception as e:
        logger.error(f"生成支付宝支付链接失败: {e}")
        return error(500, f"支付服务异常: {str(e)}")

    return success({"pay_url": pay_url, "order_id": order.id}, "支付链接已生成")


@router.get("/result")
def payment_result(request: Request):
    """支付宝同步回调 - 重定向至前端支付结果页面"""
    order_id = request.query_params.get("out_trade_no", "")
    trade_status = request.query_params.get("trade_status", "")

    # 支付宝只会回调到公网地址（natapp），直接从 Host 头获取前端地址
    frontend_url = settings.FRONTEND_URL.rstrip("/")

    return RedirectResponse(
        url=f"{frontend_url}/payment/result?out_trade_no={order_id}&order_id={order_id}&trade_status={trade_status}"
    )


@router.get("/callback")
def alipay_sync_callback(request: Request):
    """支付宝同步回调（兼容沙箱授权回调地址配置）"""
    order_id = request.query_params.get("out_trade_no", "")
    trade_status = request.query_params.get("trade_status", "")

    frontend_url = settings.FRONTEND_URL.rstrip("/")

    return RedirectResponse(
        url=f"{frontend_url}/payment/result?out_trade_no={order_id}&order_id={order_id}&trade_status={trade_status}"
    )


@router.post("/callback")
async def alipay_callback(request: Request, db: Session = Depends(get_db)):
    """支付宝异步回调"""
    # 获取回调参数
    data = dict(await request.form()) or dict(request.query_params)

    # 验证签名
    if not verify_callback(data):
        return "fail"

    # 获取订单信息
    order_id = data.get("out_trade_no", "")
    trade_no = data.get("trade_no", "")
    trade_status = data.get("trade_status", "")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return "fail"

    # 检查交易状态
    if trade_status in ("TRADE_SUCCESS", "TRADE_FINISHED"):
        if order.status == OrderStatus.PENDING_PAY:
            # 更新订单状态
            order.status = OrderStatus.PAID
            order.payment_time = beijing_now()
            order.alipay_trade_no = trade_no

            # 更新商品库存 & 标记二手为已售
            for item in order.items:
                prod = db.query(Product).filter(Product.id == item.product_id).first()
                if prod and prod.is_secondhand and (prod.stock or 0) <= 0:
                    prod.status = ProductStatus.SOLD

            db.commit()

            # 删除订单TTL
            remove_order_ttl(order.id)

            # 发送通知给用户
            try:
                create_order_status_notification(
                    db=db,
                    user_id=order.user_id,
                    order_id=order.id,
                    status=order.status.value,
                    title="订单支付成功",
                    content=f"您的订单 #{order.id} 已支付成功，金额 ￥{order.total_amount:.2f}，我们将尽快为您发货。",
                )
            except Exception as e:
                logger.warning(f"发送用户订单通知失败: {e}")

            # 发送通知给管理员
            try:
                admin_users = db.query(User).filter(User.role == UserRole.ADMIN).all()
                admin_ids = [u.id for u in admin_users]
                if admin_ids:
                    create_admin_order_notification(
                        db=db,
                        admin_user_ids=admin_ids,
                        order_id=order.id,
                        status=order.status.value,
                        title="新订单已支付",
                        content=f"订单 #{order.id} 已支付成功，金额 ￥{order.total_amount:.2f}，请及时处理。",
                    )
            except Exception as e:
                logger.warning(f"发送管理员订单通知失败: {e}")

            # 通知二手商品卖家
            try:
                notify_sellers_for_order(
                    db=db,
                    order=order,
                    status=order.status.value,
                    title="您的二手商品已被购买",
                    content_template="您的二手商品已被购买，订单 #{order_id} 已支付成功，请及时联系买家发货。",
                )
            except Exception as e:
                logger.warning(f"发送卖家订单通知失败: {e}")

    return "success"
