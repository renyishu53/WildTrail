import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SAEnum, ForeignKey
from models import Base

class QAType(str, enum.Enum): EXPERIENCE = "experience"; QUESTION = "question"; ANSWER = "answer"
class QACategory(str, enum.Enum): RISK = "risk"; BEGINNER = "beginner"; CLOTHING = "clothing"; MAINTENANCE = "maintenance"; EMERGENCY = "emergency"; TEAM = "team"
class QAStatus(str, enum.Enum): PENDING = "pending"; PUBLISHED = "published"; REJECTED = "rejected"

class QA(Base):
    __tablename__ = "qa"
    id = Column(Integer, primary_key=True, autoincrement=True)
    type = Column(SAEnum(QAType), nullable=False, index=True)
    category = Column(SAEnum(QACategory), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    content = Column(Text, nullable=False)
    parent_id = Column(Integer, ForeignKey("qa.id"), nullable=True)
    status = Column(SAEnum(QAStatus), default=QAStatus.PENDING, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    audit_reason = Column(String(500), default="")
    likes = Column(Integer, default=0)
    views = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
