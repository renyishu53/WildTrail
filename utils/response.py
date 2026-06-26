"""
统一响应工具 — success / error / paginate / 枚举值转换 / 北京时间
"""
from datetime import datetime, timezone, timedelta
from typing import Any

# 北京时间 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))


def to_beijing_time(dt: datetime) -> str:
    """将 UTC 时间转换为北京时间字符串"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    bj_dt = dt.astimezone(BEIJING_TZ)
    return bj_dt.strftime("%Y-%m-%d %H:%M:%S")


def enum_str(val: Any) -> str:
    """将枚举值转为字符串（SQLAlchemy SAEnum 兼容）"""
    return val.value if hasattr(val, 'value') else val


def success(data: Any = None, msg: str = "ok") -> dict:
    return {"code": 200, "msg": msg, "data": data}


def error(code: int = 400, msg: str = "error", data: Any = None) -> dict:
    return {"code": code, "msg": msg, "data": data}


def paginate(items: list, total: int, page: int, page_size: int) -> dict:
    return {"code": 200, "msg": "ok", "data": {
        "list": items, "total": total, "page": page, "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
    }}


def unique_by_id(items: list[dict]) -> list[dict]:
    """Return items with duplicate id values removed, preserving order."""
    seen: set[Any] = set()
    result: list[dict] = []
    for item in items:
        item_id = item.get("id")
        if item_id is None:
            result.append(item)
            continue
        if item_id in seen:
            continue
        seen.add(item_id)
        result.append(item)
    return result


def unique_by_fields(items: list[dict], fields: tuple[str, ...]) -> list[dict]:
    """Return items with duplicate field combinations removed, preserving order."""
    seen: set[tuple[Any, ...]] = set()
    result: list[dict] = []
    for item in items:
        key = tuple(item.get(field) for field in fields)
        if all(value is None or value == "" for value in key):
            result.append(item)
            continue
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result
