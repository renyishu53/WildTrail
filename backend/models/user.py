import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Enum as SAEnum
from models import Base

class UserRole(str, enum.Enum): USER = "user"; ADMIN = "admin"
class UserIdentity(str, enum.Enum): SENIOR = "senior"; BEGINNER = "beginner"
class UserStatus(str, enum.Enum): ACTIVE = "active"; BANNED = "banned"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    phone = Column(String(20), unique=True, nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.USER, nullable=False)
    identity = Column(SAEnum(UserIdentity), default=UserIdentity.BEGINNER, nullable=False)
    avatar = Column(String(500), default="")
    contact = Column(String(200), default="")
    status = Column(SAEnum(UserStatus), default=UserStatus.ACTIVE, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
