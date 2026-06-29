import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, Boolean, DateTime, Enum as SAEnum, ForeignKey
from models import Base

class ProductCategory(str, enum.Enum): CLOTHING = "clothing"; PROTECTION = "protection"; CAMPING = "camping"; FOOD = "food"
class ProductCondition(str, enum.Enum): NEW = "new"; LIKE_NEW = "like_new"; GOOD = "good"; FAIR = "fair"
class ProductStatus(str, enum.Enum): PENDING = "pending"; LISTED = "listed"; DELISTED = "delisted"; REJECTED = "rejected"; SOLD = "sold"

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    category = Column(SAEnum(ProductCategory), nullable=False, index=True)
    price = Column(Float, nullable=False)
    stock = Column(Integer, default=1)
    images = Column(Text, default="")
    description = Column(Text, default="")
    is_secondhand = Column(Boolean, default=False, index=True)
    condition = Column(SAEnum(ProductCondition), nullable=True)
    seller_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(SAEnum(ProductStatus), default=ProductStatus.LISTED, index=True)
    audit_reason = Column(String(500), default="")
    is_bundle = Column(Boolean, default=False)
    bundle_items = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
