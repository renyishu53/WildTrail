import uuid
import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import relationship
from models import Base

def generate_order_id(): return uuid.uuid4().hex[:20]

class OrderStatus(str, enum.Enum): PENDING_PAY = "pending_pay"; PAID = "paid"; CANCELLED = "cancelled"; TIMEOUT = "timeout"

class Order(Base):
    __tablename__ = "orders"
    id = Column(String(20), primary_key=True, default=generate_order_id)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    total_amount = Column(Float, nullable=False)
    status = Column(SAEnum(OrderStatus), default=OrderStatus.PENDING_PAY, index=True)
    payment_time = Column(DateTime, nullable=True)
    alipay_trade_no = Column(String(100), default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(20), ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(200), nullable=False)
    product_image = Column(String(500), default="")
    price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    order = relationship("Order", back_populates="items")
