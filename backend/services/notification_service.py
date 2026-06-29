"""
通知消息服务层 - 处理消息创建、查询、角色过滤等业务逻辑
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime
from typing import List, Optional

from models.notification import (
    Notification, NotificationType, NotificationTargetType, 
    NotificationRecipientRole
)
from models.user import User, UserRole


def _order_target_id(order_id: str) -> int:
    try:
        return int(str(order_id)[:7], 16)
    except Exception:
        return 0


def create_notification(
    db: Session,
    recipient_id: int,
    recipient_role: NotificationRecipientRole,
    type: NotificationType,
    title: str,
    content: str,
    target_type: Optional[NotificationTargetType] = None,
    target_id: Optional[int] = None,
) -> Notification:
    """创建通知"""
    notification = Notification(
        recipient_id=recipient_id,
        recipient_role=recipient_role,
        type=type,
        title=title,
        content=content,
        target_type=target_type,
        target_id=target_id,
        is_read=False,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def create_notifications_for_multiple_users(
    db: Session,
    user_ids: List[int],
    type: NotificationType,
    title: str,
    content: str,
    target_type: Optional[NotificationTargetType] = None,
    target_id: Optional[int] = None,
) -> List[Notification]:
    """为多个用户创建通知"""
    notifications = []
    for user_id in user_ids:
        notification = Notification(
            recipient_id=user_id,
            recipient_role=NotificationRecipientRole.USER,
            type=type,
            title=title,
            content=content,
            target_type=target_type,
            target_id=target_id,
            is_read=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(notification)
        notifications.append(notification)
    
    db.commit()
    # 刷新每个通知以获取ID
    for notification in notifications:
        db.refresh(notification)
    
    return notifications


def get_notifications_by_user(
    db: Session,
    user_id: int,
    user_role: UserRole,
    notification_type: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[List[Notification], int]:
    """根据用户ID和角色获取通知列表"""
    # 根据用户角色确定可接收的通知类型
    if user_role == UserRole.ADMIN:
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.ADMIN,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    else:  # UserRole.USER
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.USER,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    
    # 构建查询条件
    query = db.query(Notification).filter(
        and_(
            Notification.recipient_id == user_id,
            recipient_role_filter
        )
    )
    
    # 如果指定了特定类型，则添加类型过滤
    if notification_type:
        query = query.filter(Notification.type == notification_type)
    
    # 获取总数
    total = query.count()
    
    # 分页查询
    notifications = query.order_by(
        Notification.created_at.desc()
    ).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    
    return notifications, total


def get_unread_count_by_user(
    db: Session,
    user_id: int,
    user_role: UserRole,
) -> int:
    """获取用户的未读通知数量"""
    # 根据用户角色确定可接收的通知类型
    if user_role == UserRole.ADMIN:
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.ADMIN,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    else:  # UserRole.USER
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.USER,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    
    count = db.query(Notification).filter(
        and_(
            Notification.recipient_id == user_id,
            Notification.is_read == False,
            recipient_role_filter
        )
    ).count()
    
    return count


def mark_notification_as_read(
    db: Session,
    notification_id: int,
    user_id: int,
) -> bool:
    """标记单个通知为已读"""
    notification = db.query(Notification).filter(
        and_(
            Notification.id == notification_id,
            Notification.recipient_id == user_id
        )
    ).first()
    
    if notification:
        notification.is_read = True
        notification.updated_at = datetime.utcnow()
        db.commit()
        return True
    
    return False


def mark_all_notifications_as_read(
    db: Session,
    user_id: int,
    user_role: UserRole,
) -> bool:
    """标记所有通知为已读"""
    # 根据用户角色确定可接收的通知类型
    if user_role == UserRole.ADMIN:
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.ADMIN,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    else:  # UserRole.USER
        recipient_role_filter = or_(
            Notification.recipient_role == NotificationRecipientRole.USER,
            Notification.recipient_role == NotificationRecipientRole.BOTH
        )
    
    db.query(Notification).filter(
        and_(
            Notification.recipient_id == user_id,
            recipient_role_filter
        )
    ).update({
        "is_read": True,
        "updated_at": datetime.utcnow()
    }, synchronize_session=False)
    
    db.commit()
    return True


def create_order_status_notification(
    db: Session,
    user_id: int,
    order_id: str,
    status: str,
    title: str,
    content: str,
) -> Notification:
    """创建订单状态通知"""
    return create_notification(
        db=db,
        recipient_id=user_id,
        recipient_role=NotificationRecipientRole.USER,
        type=NotificationType.ORDER_STATUS,
        title=title,
        content=content,
        target_type=NotificationTargetType.ORDER,
        target_id=_order_target_id(order_id),  # 使用订单号前10位作为target_id
    )


def create_admin_order_notification(
    db: Session,
    admin_user_ids: List[int],
    order_id: str,
    status: str,
    title: str,
    content: str,
) -> List[Notification]:
    """向管理员发送订单状态通知"""
    notifications = []
    for admin_id in admin_user_ids:
        notification = create_notification(
            db=db,
            recipient_id=admin_id,
            recipient_role=NotificationRecipientRole.ADMIN,
            type=NotificationType.ADMIN_ORDER_STATUS,
            title=title,
            content=content,
            target_type=NotificationTargetType.ORDER,
            target_id=_order_target_id(order_id),
        )
        notifications.append(notification)
    
    return notifications


def create_post_review_notification(
    db: Session,
    user_id: int,
    post_type: str,  # 'route', 'qa', 'buddy'
    post_id: int,
    status: str,
    title: str,
    content: str,
) -> Notification:
    """创建帖子审核结果通知"""
    target_type_map = {
        'route': NotificationTargetType.ROUTE,
        'qa': NotificationTargetType.QA,
        'buddy': NotificationTargetType.BUDDY,
    }
    
    return create_notification(
        db=db,
        recipient_id=user_id,
        recipient_role=NotificationRecipientRole.USER,
        type=NotificationType.POST_REVIEW,
        title=title,
        content=content,
        target_type=target_type_map.get(post_type),
        target_id=post_id,
    )


def create_admin_post_review_notification(
    db: Session,
    admin_user_ids: List[int],
    post_type: str,  # 'route', 'qa', 'buddy'
    post_id: int,
    title: str,
    content: str,
) -> List[Notification]:
    """向管理员发送帖子审核通知"""
    target_type_map = {
        'route': NotificationTargetType.ROUTE,
        'qa': NotificationTargetType.QA,
        'buddy': NotificationTargetType.BUDDY,
    }
    
    notifications = []
    for admin_id in admin_user_ids:
        notification = create_notification(
            db=db,
            recipient_id=admin_id,
            recipient_role=NotificationRecipientRole.ADMIN,
            type=NotificationType.ADMIN_POST_REVIEW,
            title=title,
            content=content,
            target_type=target_type_map.get(post_type),
            target_id=post_id,
        )
        notifications.append(notification)
    
    return notifications


def create_secondhand_review_notification(
    db: Session,
    user_id: int,
    product_id: int,
    status: str,
    title: str,
    content: str,
) -> Notification:
    """创建二手商品审核结果通知"""
    return create_notification(
        db=db,
        recipient_id=user_id,
        recipient_role=NotificationRecipientRole.USER,
        type=NotificationType.SECONDHAND_REVIEW,
        title=title,
        content=content,
        target_type=NotificationTargetType.SECONDHAND,
        target_id=product_id,
    )


def create_admin_secondhand_review_notification(
    db: Session,
    admin_user_ids: List[int],
    product_id: int,
    title: str,
    content: str,
) -> List[Notification]:
    """向管理员发送二手商品审核通知"""
    notifications = []
    for admin_id in admin_user_ids:
        notification = create_notification(
            db=db,
            recipient_id=admin_id,
            recipient_role=NotificationRecipientRole.ADMIN,
            type=NotificationType.ADMIN_SECONDHAND_REVIEW,
            title=title,
            content=content,
            target_type=NotificationTargetType.SECONDHAND,
            target_id=product_id,
        )
        notifications.append(notification)
    
    return notifications


def create_buddy_application_notification(
    db: Session,
    user_id: int,
    buddy_id: int,
    status: str,
    title: str,
    content: str,
) -> Notification:
    """创建搭子申请结果通知"""
    return create_notification(
        db=db,
        recipient_id=user_id,
        recipient_role=NotificationRecipientRole.USER,
        type=NotificationType.BUDDY_APPLICATION,
        title=title,
        content=content,
        target_type=NotificationTargetType.BUDDY,
        target_id=buddy_id,
    )


def create_post_interaction_notification(
    db: Session,
    user_id: int,
    event: str,
    target_type: str,
    target_id: int,
    title: str,
    content: str,
) -> Notification:
    """Create like/favorite/comment notification for content owners."""
    event_type_map = {
        "like": NotificationType.POST_LIKE,
        "favorite": NotificationType.POST_FAVORITE,
        "comment": NotificationType.POST_COMMENT,
    }
    target_type_map = {
        "route": NotificationTargetType.ROUTE,
        "qa": NotificationTargetType.QA,
        "buddy": NotificationTargetType.BUDDY,
        "secondhand": NotificationTargetType.SECONDHAND,
        "product": NotificationTargetType.PRODUCT,
    }
    return create_notification(
        db=db,
        recipient_id=user_id,
        recipient_role=NotificationRecipientRole.USER,
        type=event_type_map[event],
        title=title,
        content=content,
        target_type=target_type_map[target_type],
        target_id=target_id,
    )


def create_private_message_notification(
    db: Session,
    sender_id: int,
    receiver_id: int,
    sender_name: str,
    content: str,
) -> Notification:
    """创建私信通知"""
    return create_notification(
        db=db,
        recipient_id=receiver_id,
        recipient_role=NotificationRecipientRole.USER,
        type=NotificationType.PRIVATE_MESSAGE,
        title=f"来自 {sender_name} 的私信",
        content=content,
        target_type=NotificationTargetType.USER,
        target_id=sender_id,
    )


def notify_sellers_for_order(
    db: Session,
    order,
    status: str,
    title: str,
    content_template: str,
) -> None:
    """为订单中的二手商品卖家发送通知。

    遍历订单中的所有商品，找出二手商品对应的卖家，向每位卖家发送通知。
    """
    from models.product import Product

    seller_ids: set[int] = set()
    for item in order.items:
        prod = db.query(Product).filter(Product.id == item.product_id).first()
        if prod and prod.is_secondhand and prod.seller_id:
            seller_ids.add(prod.seller_id)

    for seller_id in seller_ids:
        create_notification(
            db=db,
            recipient_id=seller_id,
            recipient_role=NotificationRecipientRole.USER,
            type=NotificationType.ORDER_STATUS,
            title=title,
            content=content_template.format(order_id=order.id),
            target_type=NotificationTargetType.ORDER,
            target_id=_order_target_id(order.id),
        )
