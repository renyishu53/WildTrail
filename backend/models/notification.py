import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum as SAEnum, ForeignKey
from models import Base


class NotificationType(str, enum.Enum):
    # 用户端消息类型
    ORDER_STATUS = "order_status"      # 订单状态变更
    ORDER_PAYMENT = "order_payment"    # 订单支付相关
    POST_REVIEW = "post_review"        # 发布帖子审核结果
    POST_LIKE = "post_like"            # 帖子被点赞
    POST_FAVORITE = "post_favorite"    # 帖子被收藏
    POST_COMMENT = "post_comment"      # 帖子收到评论
    SECONDHAND_REVIEW = "secondhand_review"  # 二手商品审核结果
    BUDDY_APPLICATION = "buddy_application"  # 搭子申请结果
    PRIVATE_MESSAGE = "private_message"      # 私信通知
    
    # 管理端消息类型
    ADMIN_POST_REVIEW = "admin_post_review"      # 用户发布帖子审核通知
    ADMIN_ORDER_STATUS = "admin_order_status"    # 订单状态变更通知
    ADMIN_SECONDHAND_REVIEW = "admin_secondhand_review"  # 二手商品审核通知


class NotificationTargetType(str, enum.Enum):
    ORDER = "order"
    ROUTE = "route"
    QA = "qa"
    BUDDY = "buddy"
    SECONDHAND = "secondhand"
    PRODUCT = "product"
    USER = "user"


class NotificationRecipientRole(str, enum.Enum):
    USER = "user"      # 普通用户
    ADMIN = "admin"    # 管理员
    BOTH = "both"      # 两者都接收


class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(SAEnum(NotificationType), nullable=False, index=True)
    recipient_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)  # 接收者ID
    recipient_role = Column(SAEnum(NotificationRecipientRole), nullable=False, index=True)  # 接收者角色
    title = Column(String(200), nullable=False)  # 通知标题
    content = Column(Text, nullable=False)       # 通知内容
    target_type = Column(SAEnum(NotificationTargetType), nullable=True, index=True)  # 目标类型
    target_id = Column(Integer, nullable=True, index=True)  # 目标ID
    is_read = Column(Boolean, default=False, index=True)    # 是否已读
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
