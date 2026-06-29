import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Enum as SAEnum, ForeignKey
from models import Base

class RouteCategory(str, enum.Enum): SHORT = "short"; DAY_HIKE = "day_hike"; HEAVY = "heavy"; CAMPING = "camping"
class RouteDifficulty(str, enum.Enum): EASY = "easy"; MEDIUM = "medium"; HARD = "hard"
class RouteStatus(str, enum.Enum): PENDING = "pending"; PUBLISHED = "published"; REJECTED = "rejected"; OFFLINE = "offline"

class HikingRoute(Base):
    __tablename__ = "routes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    category = Column(SAEnum(RouteCategory), nullable=False, index=True)
    region = Column(String(100), nullable=False, index=True)
    distance = Column(Float, nullable=False)
    elevation = Column(Integer, nullable=False)
    difficulty = Column(SAEnum(RouteDifficulty), nullable=False)
    season = Column(String(50), default="全年")
    description = Column(Text, nullable=False)
    supplies = Column(Text, default="")
    risk_tips = Column(Text, default="")
    cover_image = Column(String(500), default="")
    images = Column(Text, default="")
    status = Column(SAEnum(RouteStatus), default=RouteStatus.PENDING, index=True)
    publisher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    audit_reason = Column(String(500), default="")
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
