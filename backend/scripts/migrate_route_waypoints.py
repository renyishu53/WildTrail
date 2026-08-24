"""Create the optional route waypoint table for existing deployments."""
import sys
from pathlib import Path

from sqlalchemy import inspect, text

# Allow ``python scripts/migrate_route_waypoints.py`` from the backend folder.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from models import engine


def main() -> None:
    inspector = inspect(engine)
    if "route_waypoints" in inspector.get_table_names():
        print("route_waypoints already exists")
        return
    ddl = """
    CREATE TABLE route_waypoints (
        id INT AUTO_INCREMENT PRIMARY KEY,
        route_id INT NOT NULL,
        sequence INT NOT NULL DEFAULT 1,
        name VARCHAR(120) NOT NULL,
        latitude DOUBLE NULL,
        longitude DOUBLE NULL,
        distance_from_start DOUBLE NULL,
        elevation INT NULL,
        note TEXT,
        INDEX idx_route_waypoints_route (route_id, sequence),
        CONSTRAINT fk_route_waypoints_route FOREIGN KEY (route_id)
            REFERENCES routes(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    with engine.begin() as connection:
        connection.execute(text(ddl))
    print("created route_waypoints")


if __name__ == "__main__":
    main()
