"""
通知消息路由 - 用户端/管理端消息通知
"""
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy.orm import Session

from models import get_db
from models.user import User, UserRole
from models.notification import NotificationType
from services.notification_service import (
    get_notifications_by_user,
    get_unread_count_by_user,
    mark_notification_as_read,
    mark_all_notifications_as_read
)
from utils.response import success, error

router = APIRouter(prefix="/api/notifications", tags=["通知消息"])


@router.get("")
def get_notifications(
    request: Request,
    type: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """获取通知列表 - 根据用户角色返回对应类型的通知"""
    user_id = getattr(request.state, 'user_id', None)
    user_role = getattr(request.state, 'user_role', UserRole.USER)
    
    if not user_id:
        return error(401, "未授权访问")
    
    # 将字符串类型的type转换为枚举类型
    notification_type = None
    if type:
        try:
            notification_type = NotificationType(type)
        except ValueError:
            return error(400, f"无效的通知类型: {type}")
    
    notifications, total = get_notifications_by_user(
        db, user_id, user_role, notification_type, page, page_size
    )
    
    # 转换为前端需要的格式
    items = []
    for notification in notifications:
        items.append({
            "id": notification.id,
            "type": notification.type,
            "title": notification.title,
            "content": notification.content,
            "target_type": notification.target_type,
            "target_id": notification.target_id,
            "is_read": notification.is_read,
            "created_at": (notification.created_at.isoformat() + "Z") if notification.created_at else None,
        })
    
    return success({
        "list": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
    })


@router.get("/unread-count")
def get_unread_count(request: Request, db: Session = Depends(get_db)):
    """获取未读通知数量"""
    user_id = getattr(request.state, 'user_id', None)
    user_role = getattr(request.state, 'user_role', UserRole.USER)
    
    if not user_id:
        return error(401, "未授权访问")
    
    count = get_unread_count_by_user(db, user_id, user_role)
    return success({"count": count})


@router.put("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """标记单条通知为已读"""
    user_id = getattr(request.state, 'user_id', None)
    
    if not user_id:
        return error(401, "未授权访问")
    
    success_flag = mark_notification_as_read(db, notification_id, user_id)
    
    if success_flag:
        return success(msg="已标记为已读")
    else:
        return error(404, "通知不存在或无权限访问")


@router.put("/read-all")
def mark_all_notifications_read(
    request: Request,
    db: Session = Depends(get_db),
):
    """标记所有通知为已读"""
    user_id = getattr(request.state, 'user_id', None)
    user_role = getattr(request.state, 'user_role', UserRole.USER)
    
    if not user_id:
        return error(401, "未授权访问")
    
    mark_all_notifications_as_read(db, user_id, user_role)
    return success(msg="全部已读")
