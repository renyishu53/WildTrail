from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import SessionLocal  # noqa: E402
from models.order import OrderItem  # noqa: E402
from models.product import Product  # noqa: E402
from models.route import HikingRoute  # noqa: E402
from models.user import User  # noqa: E402,F401


STATIC_ROOT = Path(__file__).resolve().parent.parent / "static"
SCENES = ("routes", "products", "secondhand")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def split_urls(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip() for item in value.split(",") if item.strip()}


def collect_referenced_urls() -> set[str]:
    db = SessionLocal()
    try:
        urls: set[str] = set()
        for route in db.query(HikingRoute).all():
            urls.update(split_urls(route.images))
            urls.update(split_urls(route.cover_image))
        for product in db.query(Product).all():
            urls.update(split_urls(product.images))
        for item in db.query(OrderItem).all():
            urls.update(split_urls(item.product_image))
        return urls
    finally:
        db.close()


def url_for_file(path: Path) -> str:
    relative = path.relative_to(STATIC_ROOT).as_posix()
    return f"/static/{relative}"


def find_unused_files() -> list[Path]:
    referenced = collect_referenced_urls()
    unused: list[Path] = []
    for scene in SCENES:
        scene_dir = STATIC_ROOT / scene
        if not scene_dir.exists():
            continue
        for path in scene_dir.iterdir():
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                if url_for_file(path) not in referenced:
                    unused.append(path)
    return sorted(unused)


def move_unused_files(unused: list[Path]) -> Path | None:
    if not unused:
        return None
    backup_root = STATIC_ROOT / "_unused_backup" / datetime.now().strftime("%Y%m%d_%H%M%S")
    for path in unused:
        target = backup_root / path.relative_to(STATIC_ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
    return backup_root


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Move unreferenced static images to a backup folder.")
    parser.add_argument("--apply", action="store_true", help="Move files. Without this flag, only prints a dry run.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    unused = find_unused_files()
    print(f"Unused image files: {len(unused)}")
    for path in unused:
        print(path)

    if not args.apply:
        print("Dry run only. Re-run with --apply to move these files.")
        return 0

    backup_root = move_unused_files(unused)
    if backup_root:
        print(f"Moved unused files to: {backup_root}")
    else:
        print("No unused files to move.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
