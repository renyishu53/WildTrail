from __future__ import annotations

import argparse
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import SessionLocal  # noqa: E402
from models.buddy import HikingBuddy  # noqa: E402
from models.favorite import Comment, Favorite  # noqa: E402
from models.notification import Notification  # noqa: E402
from models.order import OrderItem  # noqa: E402
from models.product import Product  # noqa: E402
from models.route import HikingRoute  # noqa: E402
from models.user import User  # noqa: E402,F401


ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DEFAULT_SOURCE_ROOT = Path(r"D:\pyton_feisi\images\project2_images")
DEFAULT_STATIC_ROOT = Path(__file__).resolve().parent.parent / "static"

ROUTE_PREFIX_RULES = (
    ("huangshan", ("黄山",)),
    ("wugongshan", ("武功山",)),
    ("xihu", ("西湖",)),
    ("siguniang", ("四姑娘",)),
    ("yubeng", ("雨崩",)),
    ("changcheng", ("长城", "箭扣")),
    ("moganshan", ("莫干山",)),
    ("huihang", ("徽杭",)),
    ("daocheng", ("稻城", "亚丁")),
    ("htx", ("虎跳峡",)),
)

PRODUCT_PREFIX_RULES = (
    ("chongfengyi", ("Beta AR", "冲锋衣")),
    ("shoe", ("哥伦比亚", "OutDry", "徒步鞋")),
    ("trekking", ("Black Diamond", "登山杖")),
    ("camp", ("牧高笛", "帐篷", "冷山")),
    ("bag", ("Osprey", "Kestrel", "背包")),
    ("shuidai", ("黑冰", "G700", "羽绒睡袋")),
    ("toudeng", ("山力士", "头灯", "H150")),
    ("jijiubao", ("急救包",)),
    ("mifan", ("山之厨", "自热米饭")),
    ("nengliangjiao", ("GU", "能量胶")),
    ("zhuarongyi", ("Patagonia", "R1")),
    ("zhuanrongyi", ("Patagonia", "R1")),
    ("lutou", ("BRS", "炉头")),
    ("shuidai", ("水袋",)),
    ("trekking", ("徒步背包",)),
)

SECONDHAND_PREFIX_RULES = (
    ("atom", ("Atom LT", "棉服")),
    ("gregory", ("格里高利", "Baltoro")),
    ("MSR", ("MSR", "Hubba")),
)


@dataclass(frozen=True)
class ImageSet:
    prefix: str
    urls: tuple[str, ...]

    @property
    def joined(self) -> str:
        return ",".join(self.urls)

    @property
    def cover(self) -> str:
        return self.urls[0] if self.urls else ""


def text_contains_all(value: str, needles: Iterable[str]) -> bool:
    lowered = value.lower()
    return all(needle.lower() in lowered for needle in needles)


def pick_prefix(value: str, rules: Iterable[tuple[str, tuple[str, ...]]]) -> str | None:
    for prefix, needles in rules:
        if text_contains_all(value, needles):
            return prefix
    return None


def copy_source_images(source_root: Path, static_root: Path) -> None:
    for scene in ("routes", "products", "secondhand"):
        src_dir = source_root / scene
        dst_dir = static_root / scene
        if not src_dir.exists():
            continue
        dst_dir.mkdir(parents=True, exist_ok=True)
        for src in src_dir.rglob("*"):
            if src.is_file() and src.suffix.lower() in ALLOWED_EXTENSIONS:
                shutil.copy2(src, dst_dir / src.name)


def image_sort_key(path: Path) -> tuple[int, int, str]:
    stem = path.stem
    index = 9999
    if "_" in stem:
        maybe_index = stem.rsplit("_", 1)[1]
        if maybe_index.isdigit():
            index = int(maybe_index)
    ext_rank = {".jpg": 0, ".jpeg": 1, ".png": 2, ".webp": 3, ".gif": 4}
    return index, ext_rank.get(path.suffix.lower(), 99), path.name.lower()


def build_image_sets(static_root: Path) -> dict[str, dict[str, ImageSet]]:
    result: dict[str, dict[str, ImageSet]] = {}
    for scene in ("routes", "products", "secondhand"):
        scene_dir = static_root / scene
        grouped: dict[str, list[Path]] = defaultdict(list)
        if scene_dir.exists():
            for path in scene_dir.iterdir():
                if path.is_file() and path.suffix.lower() in ALLOWED_EXTENSIONS:
                    prefix = path.stem.split("_", 1)[0]
                    grouped[prefix].append(path)

        scene_sets: dict[str, ImageSet] = {}
        for prefix, paths in grouped.items():
            chosen_by_index: dict[int, Path] = {}
            for path in sorted(paths, key=image_sort_key):
                index = image_sort_key(path)[0]
                if index == 9999:
                    continue
                chosen_by_index.setdefault(index, path)
            chosen = [chosen_by_index[idx] for idx in sorted(chosen_by_index)[:3]]
            if chosen:
                scene_sets[prefix] = ImageSet(
                    prefix=prefix,
                    urls=tuple(f"/static/{scene}/{path.name}" for path in chosen),
                )
        result[scene] = scene_sets
    return result


def route_dedupe_key(route: HikingRoute) -> tuple:
    return (
        route.title,
        route.region,
        float(route.distance or 0),
        int(route.elevation or 0),
    )


def product_dedupe_key(product: Product) -> tuple:
    category = product.category.value if hasattr(product.category, "value") else product.category
    condition = product.condition.value if product.condition and hasattr(product.condition, "value") else product.condition
    return (
        product.name,
        category,
        float(product.price or 0),
        bool(product.is_secondhand),
        condition,
    )


def choose_keep(items):
    return sorted(items, key=lambda item: (getattr(item, "created_at", None) is None, getattr(item, "created_at", None), item.id))[0]


def rewrite_route_references(db, duplicate_id: int, keep_id: int) -> None:
    db.query(HikingBuddy).filter(HikingBuddy.route_id == duplicate_id).update(
        {HikingBuddy.route_id: keep_id},
        synchronize_session=False,
    )
    db.query(Favorite).filter(
        Favorite.target_type == "route",
        Favorite.target_id == duplicate_id,
    ).update({Favorite.target_id: keep_id}, synchronize_session=False)
    db.query(Comment).filter(
        Comment.target_type == "route",
        Comment.target_id == duplicate_id,
    ).update({Comment.target_id: keep_id}, synchronize_session=False)
    db.query(Notification).filter(
        Notification.target_type == "route",
        Notification.target_id == duplicate_id,
    ).update({Notification.target_id: keep_id}, synchronize_session=False)


def rewrite_product_references(db, duplicate_id: int, keep_id: int, is_secondhand: bool) -> None:
    db.query(OrderItem).filter(OrderItem.product_id == duplicate_id).update(
        {OrderItem.product_id: keep_id},
        synchronize_session=False,
    )
    favorite_type = "secondhand" if is_secondhand else "product"
    db.query(Favorite).filter(
        Favorite.target_type == favorite_type,
        Favorite.target_id == duplicate_id,
    ).update({Favorite.target_id: keep_id}, synchronize_session=False)
    db.query(Notification).filter(
        Notification.target_type == favorite_type,
        Notification.target_id == duplicate_id,
    ).update({Notification.target_id: keep_id}, synchronize_session=False)


def apply_route_images(route: HikingRoute, image_sets: dict[str, ImageSet]) -> bool:
    prefix = pick_prefix(route.title or "", ROUTE_PREFIX_RULES)
    if not prefix or prefix not in image_sets:
        return False
    image_set = image_sets[prefix]
    route.images = image_set.joined
    route.cover_image = image_set.cover
    return True


def apply_product_images(product: Product, product_sets: dict[str, ImageSet], secondhand_sets: dict[str, ImageSet]) -> bool:
    if product.is_secondhand:
        prefix = pick_prefix(product.name or "", SECONDHAND_PREFIX_RULES)
        image_sets = secondhand_sets
    else:
        prefix = pick_prefix(product.name or "", PRODUCT_PREFIX_RULES)
        image_sets = product_sets
    if not prefix or prefix not in image_sets:
        product.images = ""
        return False
    product.images = image_sets[prefix].joined
    return True


def dedupe_and_fix(source_root: Path, static_root: Path, dry_run: bool = False) -> None:
    copy_source_images(source_root, static_root)
    image_sets = build_image_sets(static_root)

    db = SessionLocal()
    try:
        route_image_updates = 0
        route_delete_count = 0
        routes_by_key: dict[tuple, list[HikingRoute]] = defaultdict(list)
        for route in db.query(HikingRoute).order_by(HikingRoute.id).all():
            routes_by_key[route_dedupe_key(route)].append(route)

        for routes in routes_by_key.values():
            keep = choose_keep(routes)
            if apply_route_images(keep, image_sets["routes"]):
                route_image_updates += 1
            for duplicate in routes:
                if duplicate.id == keep.id:
                    continue
                rewrite_route_references(db, duplicate.id, keep.id)
                db.delete(duplicate)
                route_delete_count += 1

        product_image_updates = 0
        product_delete_count = 0
        products_by_key: dict[tuple, list[Product]] = defaultdict(list)
        for product in db.query(Product).order_by(Product.id).all():
            products_by_key[product_dedupe_key(product)].append(product)

        for products in products_by_key.values():
            keep = choose_keep(products)
            if apply_product_images(keep, image_sets["products"], image_sets["secondhand"]):
                product_image_updates += 1
            for duplicate in products:
                if duplicate.id == keep.id:
                    continue
                rewrite_product_references(db, duplicate.id, keep.id, bool(keep.is_secondhand))
                db.delete(duplicate)
                product_delete_count += 1

        if dry_run:
            db.rollback()
            print("Dry run only; no database changes committed.")
        else:
            db.commit()

        print(f"Route images updated: {route_image_updates}")
        print(f"Route duplicates removed: {route_delete_count}")
        print(f"Product images updated: {product_image_updates}")
        print(f"Product duplicates removed: {product_delete_count}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deduplicate routes/products and fix image mappings.")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE_ROOT), help="Local source image root")
    parser.add_argument("--static-root", default=str(DEFAULT_STATIC_ROOT), help="Project static root")
    parser.add_argument("--dry-run", action="store_true", help="Rollback database changes after calculating updates")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dedupe_and_fix(Path(args.source), Path(args.static_root), args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
