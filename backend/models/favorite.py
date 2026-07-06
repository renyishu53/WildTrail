import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SAEnum, ForeignKey
from models import Base

class FavoriteType(str, enum.Enum): ROUTE = "route"; PRODUCT = "product"; QA = "qa"; BUDDY = "buddy"; SECONDHAND = "secondhand"
class CommentType(str, enum.Enum): ROUTE = "route"; QA = "qa"; BUDDY = "buddy"


def _enum_values(enum_cls):
    return [item.value for item in enum_cls]

class Favorite(Base):
    __tablename__ = "favorites"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    target_type = Column(SAEnum(FavoriteType, values_callable=_enum_values), nullable=False)
    target_id = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    target_type = Column(SAEnum(CommentType), nullable=False)
    target_id = Column(Integer, nullable=False)
    parent_id = Column(Integer, nullable=True, default=None)
    content = Column(Text, nullable=False)
    likes = Column(Integer, default=0)  # 评论点赞数
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
