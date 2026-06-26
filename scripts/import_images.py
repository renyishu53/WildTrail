from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import Base, SessionLocal, engine  # noqa: E402
from models.product import Product  # noqa: E402
from models.route import HikingRoute  # noqa: E402
from models.user import User  # noqa: E402,F401

ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
DEFAULT_SOURCE_ROOT = Path(r'D:\pyton_feisi\images\project2_images')
DEFAULT_OUTPUT_ROOT = Path('static')

ROUTE_TITLE_BY_KEY = {
    'huangshan': '????????',
    'wugongshan': '?????????',
    'xihu': '??????',
    'siguniang': '????????',
    'yubeng': '?????',
    'changcheng': '???????',
    'moganshan': '???????',
    'huihang': '??????',
    'daocheng': '??????',
    'htx': '???????',
}

PRODUCT_NAME_BY_KEY = {
    'chongfengyi': '??? Beta AR ???',
    'shoe': '??????? OutDry',
    'lutou': 'Black Diamond ???',
    'camp': '??? ???? ??3',
    'bag': 'Osprey Kestrel 48L ??',
    'zhuarongyi': '?? G700 ????',
    'toudeng': '??? ?? H150',
    'jijiubao': '????? 36??',
    'mifan': '??? ??????',
    'nengliangjiao': 'GU ??? ???',
    'shuidai': '????',
    'trekking': '????',
}

SECONDHAND_NAME_BY_KEY = {
    'atom': '?? ??? Atom LT ??',
    'gregory': '?? ???? Baltoro 65L ??',
    'msr': '?? MSR Hubba NX ????',
}


@dataclass
class ImportedImage:
    source: Path
    url: str
    scene: str


def ensure_schema() -> None:
    Base.metadata.create_all(bind=engine)


def normalize_key(value: str) -> str:
    return ''.join(ch.lower() for ch in value if ch.isalnum())


def name_matches(candidate: str, *needles: str) -> bool:
    normalized = normalize_key(candidate)
    return any(normalize_key(needle) in normalized or normalized in normalize_key(needle) for needle in needles)


def copy_image(src: Path, scene: str, output_root: Path) -> ImportedImage:
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(src)
    if src.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError(f'Unsupported image type: {src.suffix}')

    target_dir = output_root / scene
    target_dir.mkdir(parents=True, exist_ok=True)
    target_name = src.name
    target_path = target_dir / target_name
    if target_path.exists():
        stem = src.stem
        suffix = src.suffix.lower()
        counter = 1
        while target_path.exists():
            target_name = f'{stem}_{counter}{suffix}'
            target_path = target_dir / target_name
            counter += 1
    shutil.copy2(src, target_path)
    return ImportedImage(source=src, url=f'/static/{scene}/{target_name}', scene=scene)


def list_scene_files(scene_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in scene_dir.rglob('*')
        if path.is_file() and path.suffix.lower() in ALLOWED_EXTENSIONS
    )


def group_by_prefix(files: list[Path]) -> dict[str, list[Path]]:
    grouped: dict[str, list[Path]] = {}
    for file_path in files:
        prefix = file_path.stem.split('_', 1)[0]
        grouped.setdefault(prefix, []).append(file_path)
    for items in grouped.values():
        items.sort()
    return grouped


def build_manifest(source_root: Path, output_root: Path) -> tuple[dict[str, list[dict[str, Any]]], list[ImportedImage]]:
    manifest: dict[str, list[dict[str, Any]]] = {}
    imported_all: list[ImportedImage] = []

    for scene in ('routes', 'products', 'secondhand'):
        scene_dir = source_root / scene
        if not scene_dir.exists():
            continue

        grouped = group_by_prefix(list_scene_files(scene_dir))
        manifest[scene] = []
        for prefix, files in sorted(grouped.items()):
            urls: list[str] = []
            copied_sources: list[str] = []
            for file_path in files[:3]:
                imported = copy_image(file_path, scene, output_root)
                imported_all.append(imported)
                urls.append(imported.url)
                copied_sources.append(str(file_path))
            if urls:
                manifest[scene].append(
                    {
                        'key': prefix,
                        'source_files': copied_sources,
                        'images': urls,
                        'cover_image': urls[0],
                    }
                )

    return manifest, imported_all


def write_manifest(path: Path, manifest: dict[str, list[dict[str, Any]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)


def update_database(manifest: dict[str, list[dict[str, Any]]]) -> None:
    db = SessionLocal()
    try:
        route_rows = db.query(HikingRoute).all()
        product_rows = db.query(Product).all()

        route_updates = 0
        for entry in manifest.get('routes', []):
            route_name = ROUTE_TITLE_BY_KEY.get(str(entry.get('key', '')).lower())
            if not route_name:
                continue
            for route in route_rows:
                if name_matches(route.title, route_name):
                    route.cover_image = entry['cover_image']
                    route.images = ','.join(entry['images'])
                    route_updates += 1

        product_updates = 0
        for entry in manifest.get('products', []):
            product_name = PRODUCT_NAME_BY_KEY.get(str(entry.get('key', '')).lower())
            if not product_name:
                continue
            for product in product_rows:
                if product.is_secondhand:
                    continue
                if name_matches(product.name, product_name):
                    product.images = ','.join(entry['images'])
                    product_updates += 1

        secondhand_updates = 0
        for entry in manifest.get('secondhand', []):
            product_name = SECONDHAND_NAME_BY_KEY.get(str(entry.get('key', '')).lower())
            if not product_name:
                continue
            for product in product_rows:
                if not product.is_secondhand:
                    continue
                if name_matches(product.name, product_name):
                    product.images = ','.join(entry['images'])
                    secondhand_updates += 1

        db.commit()
        print(f'Updated routes: {route_updates}')
        print(f'Updated products: {product_updates}')
        print(f'Updated secondhand: {secondhand_updates}')
    finally:
        db.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Import local images into static/.')
    parser.add_argument('--source', default=str(DEFAULT_SOURCE_ROOT), help='Source root folder')
    parser.add_argument('--output-root', default=str(DEFAULT_OUTPUT_ROOT), help='Target static folder')
    parser.add_argument('--write-manifest', help='Write manifest JSON to this path')
    parser.add_argument('--update-db', action='store_true', help='Write image URLs back into database')
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ensure_schema()

    source_root = Path(args.source).resolve()
    output_root = Path(args.output_root).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    if not source_root.exists():
        raise FileNotFoundError(source_root)

    manifest, imported = build_manifest(source_root, output_root)

    print('Imported images:')
    for item in imported:
        print(f'  [{item.scene}] {item.source} -> {item.url}')

    if args.write_manifest:
        write_manifest(Path(args.write_manifest), manifest)
        print(f'Manifest written to: {args.write_manifest}')

    if args.update_db:
        update_database(manifest)

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
