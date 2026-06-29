import enum
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Date, Text, DateTime, Enum as SAEnum, ForeignKey
from models import Base

class FitnessLevel(str, enum.Enum): BEGINNER = "beginner"; MEDIUM = "medium"; INTENSE = "intense"
class BuddyStatus(str, enum.Enum): PENDING = "pending"; RECRUITING = "recruiting"; FULL = "full"; COMPLETED = "completed"; CANCELLED = "cancelled"
class ApplicationStatus(str, enum.Enum): PENDING = "pending"; APPROVED = "approved"; REJECTED = "rejected"

class HikingBuddy(Base):
    __tablename__ = "hiking_buddies"
    id = Column(Integer, primary_key=True, autoincrement=True)
    route_id = Column(Integer, ForeignKey("routes.id"), nullable=True)
    custom_route = Column(String(200), default="")
    departure_date = Column(Date, nullable=False)
    fitness_level = Column(SAEnum(FitnessLevel), nullable=False)
    recruit_count = Column(Integer, default=2)
    description = Column(Text, default="")
    publisher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(SAEnum(BuddyStatus), default=BuddyStatus.RECRUITING, index=True)
    likes = Column(Integer, default=0)
    views = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class BuddyApplication(Base):
    __tablename__ = "buddy_applications"
    id = Column(Integer, primary_key=True, autoincrement=True)
    buddy_id = Column(Integer, ForeignKey("hiking_buddies.id"), nullable=False)
    applicant_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    intro = Column(Text, default="")
    experience = Column(Text, default="")
    equipment = Column(Text, default="")
    phone = Column(String(20), default="")
    status = Column(SAEnum(ApplicationStatus), default=ApplicationStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
