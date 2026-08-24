from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=40,
    pool_recycle=3600,
    pool_pre_ping=True,  # 取连接前探活，自动剔除失效连接
    pool_timeout=10,     # 连接池等待上限10秒，避免无限排队
    connect_args={"connect_timeout": 5},  # MySQL 建连超时5秒，防止网络抖动挂死事件循环
    echo=settings.SQL_ECHO,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
