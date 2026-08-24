from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text

from models import Base


class RouteWaypoint(Base):
    """关键路线节点，可逐步补录，不影响旧路线数据。"""

    __tablename__ = "route_waypoints"

    id = Column(Integer, primary_key=True, autoincrement=True)
    route_id = Column(Integer, ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence = Column(Integer, nullable=False, default=1)
    name = Column(String(120), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    distance_from_start = Column(Float, nullable=True)
    elevation = Column(Integer, nullable=True)
    note = Column(Text, default="")
