"""
徒步路线路由 - 搜索、详情、创建、点赞、评论
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, HTTPException, Query
from pydantic import BaseModel
from typing import Literal
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from models import get_db
from models.route import HikingRoute, RouteStatus
from models.route_waypoint import RouteWaypoint
from models.favorite import Comment, CommentType, Favorite, FavoriteType
from models.user import User, UserRole
from utils.response import success, error, paginate, to_beijing_time, unique_by_id
from services.es_service import search as es_search, sync_document, delete_document
from services.notification_service import (
    create_post_review_notification,
    create_admin_post_review_notification,
    create_post_interaction_notification,
)
from elasticsearch import ApiError

router = APIRouter(prefix="/api/routes", tags=["徒步路线"])


# ─── 请求体模型 ───────────────────────────────────────────

class RouteCreateBody(BaseModel):
    title: str
    category: Literal["day_hike", "short", "heavy", "camping"] = "day_hike"
    region: str
    distance: float
    elevation: int
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    season: str = "全年"
    description: str
    supplies: str = ""
    risk_tips: str = ""
    cover_image: str = ""
    images: str | list[str] = ""


class CommentBody(BaseModel):
    content: str
    parent_id: int | None = None


class WaypointBody(BaseModel):
    sequence: int = 1
    name: str
    latitude: float | None = None
    longitude: float | None = None
    distance_from_start: float | None = None
    elevation: int | None = None
    note: str = ""


def _split_images(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _join_images(value: str | list[str] | None) -> str:
    if isinstance(value, list):
        return ",".join(item.strip() for item in value if item and item.strip())
    return value or ""


def _normalize_text(value: str | None) -> str:
    return (value or "").strip().lower()


def _estimated_duration_hours(distance: float | None, elevation: int | None) -> float | None:
    """Estimate moving time from existing route metrics (Naismith-style baseline)."""
    if distance is None:
        return None
    return round(max(float(distance) / 4.0 + max(int(elevation or 0), 0) / 600.0, 0.5), 1)


def _freshness_days(updated_at: datetime | None, created_at: datetime | None) -> int | None:
    value = updated_at or created_at
    if not value:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - value).days)


def _route_completeness(route: HikingRoute) -> int:
    fields = [route.description, route.supplies, route.risk_tips, route.cover_image, route.season]
    return round(sum(bool(str(value or '').strip()) for value in fields) / len(fields) * 100)


# ─── ES同步辅助 ───────────────────────────────────────────

def _sync_route_to_es(route: HikingRoute) -> None:
    """同步路线到ES（已发布则同步，否则删除）"""
    doc = {
        "id": route.id,
        "title": route.title,
        "category": route.category.value if hasattr(route.category, 'value') else route.category,
        "region": route.region,
        "distance": route.distance,
        "elevation": route.elevation,
        "difficulty": route.difficulty.value if hasattr(route.difficulty, 'value') else route.difficulty,
        "season": route.season,
        "description": route.description,
        "supplies": route.supplies,
        "risk_tips": route.risk_tips,
        "cover_image": route.cover_image,
        "images": _split_images(route.images),
        "status": route.status.value if hasattr(route.status, 'value') else route.status,
        "publisher_id": route.publisher_id,
        "views": route.views,
        "likes": route.likes,
        "created_at": route.created_at.isoformat() if route.created_at else None,
        "updated_at": route.updated_at.isoformat() if route.updated_at else None,
    }
    if route.status == RouteStatus.PUBLISHED:
        sync_document("routes", route.id, doc)
    else:
        delete_document("routes", route.id)


# ─── 接口 ─────────────────────────────────────────────────

@router.get("")
def search_routes(
    keyword: str = Query(default=""),
    category: str = Query(default=""),
    region: str = Query(default=""),
    difficulty: str = Query(default=""),
    season: str = Query(default=""),
    sort: Literal["recommended", "latest", "updated", "popular", "favorites", "distance_asc", "difficulty"] = Query(default="recommended"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Search published routes from DB with stable de-duplication."""
    query = db.query(HikingRoute).filter(HikingRoute.status == RouteStatus.PUBLISHED)
    if category:
        query = query.filter(HikingRoute.category == category)
    if region:
        query = query.filter(HikingRoute.region.ilike(f"%{region.strip()}%"))
    if difficulty:
        query = query.filter(HikingRoute.difficulty == difficulty)
    if season:
        query = query.filter(HikingRoute.season.ilike(f"%{season.strip()}%"))

    rows = query.order_by(HikingRoute.created_at.desc(), HikingRoute.id.desc()).all()
    keyword_text = keyword.strip().lower()
    favorite_counts = dict(
        db.query(Favorite.target_id, func.count(Favorite.id)).filter(
            Favorite.target_type == FavoriteType.ROUTE,
        ).group_by(Favorite.target_id).all()
    )
    items = []
    for route in rows:
        images = _split_images(route.images)
        if not images and route.cover_image:
            images = [route.cover_image]
        item = {
            "id": route.id,
            "title": route.title,
            "category": route.category.value if hasattr(route.category, "value") else route.category,
            "region": route.region,
            "distance": route.distance,
            "elevation": route.elevation,
            "difficulty": route.difficulty.value if hasattr(route.difficulty, "value") else route.difficulty,
            "season": route.season,
            "description": route.description,
            "supplies": route.supplies,
            "risk_tips": route.risk_tips,
            "cover_image": route.cover_image,
            "images": images,
            "image": images[0] if images else "",
            "status": route.status.value if hasattr(route.status, "value") else route.status,
            "publisher_id": route.publisher_id,
            "views": route.views,
            "likes": route.likes,
            "likes_count": route.likes,
            "favorites_count": favorite_counts.get(route.id, 0),
            "created_at": to_beijing_time(route.created_at),
            "updated_at": to_beijing_time(route.updated_at),
            "estimated_duration_hours": _estimated_duration_hours(route.distance, route.elevation),
            "freshness_days": _freshness_days(route.updated_at, route.created_at),
            "completeness_score": _route_completeness(route),
        }
        haystack = f"{item.get('title') or ''} {item.get('region') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_id(items)
    difficulty_rank = {"easy": 1, "medium": 2, "hard": 3}
    if sort == "latest":
        items.sort(key=lambda item: (item.get("created_at") or "", item["id"]), reverse=True)
    elif sort == "updated":
        items.sort(key=lambda item: (item.get("updated_at") or item.get("created_at") or "", item["id"]), reverse=True)
    elif sort == "popular":
        items.sort(key=lambda item: (item.get("views", 0) + item.get("likes", 0) * 4, item["id"]), reverse=True)
    elif sort == "favorites":
        items.sort(key=lambda item: (item.get("favorites_count", 0), item["id"]), reverse=True)
    elif sort == "distance_asc":
        items.sort(key=lambda item: (item.get("distance") is None, item.get("distance") or 0, item["id"]))
    elif sort == "difficulty":
        items.sort(key=lambda item: (difficulty_rank.get(item.get("difficulty"), 99), item["id"]))
    else:
        items.sort(key=lambda item: (
            item.get("completeness_score", 0),
            item.get("views", 0) + item.get("likes", 0) * 4 + item.get("favorites_count", 0) * 6,
            item.get("updated_at") or item.get("created_at") or "",
        ), reverse=True)
    total = len(items)
    start_idx = (page - 1) * page_size
    return paginate(items[start_idx:start_idx + page_size], total, page, page_size)


@router.get("/{route_id}")
def get_route(route_id: int, request: Request, db: Session = Depends(get_db)):
    """获取路线详情（含评论）"""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    # 增加浏览量
    if route.status != RouteStatus.PUBLISHED and route.status != RouteStatus.OFFLINE:
        return error(404, "路线不存在或尚未发布")
    if route.status == RouteStatus.OFFLINE and route.publisher_id != request.state.user_id:
        return error(404, "路线不存在或尚未发布")

    route.views = (route.views or 0) + 1
    db.commit()
    try:
        _sync_route_to_es(route)
    except Exception:
        pass

    # 获取评论
    comments = db.query(Comment).filter(
        Comment.target_type == CommentType.ROUTE,
        Comment.target_id == route_id,
        Comment.parent_id.is_(None),
    ).order_by(Comment.created_at.desc()).all()
    comment_ids = [c.id for c in comments]
    replies = []
    if comment_ids:
        replies = db.query(Comment).filter(
            Comment.target_type == CommentType.ROUTE,
            Comment.parent_id.in_(comment_ids),
        ).order_by(Comment.created_at.asc()).all()
    all_comments = [*comments, *replies]
    comment_user_ids = [c.user_id for c in all_comments]
    comment_users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(comment_user_ids)).all() if comment_user_ids else []
    comment_user_map = {
        user.id: {"username": user.username, "avatar": user.avatar}
        for user in comment_users
    }

    # 获取发布者信息
    publisher = db.query(User).filter(User.id == route.publisher_id).first()
    publisher_info = {
        "publisher_id": route.publisher_id,
        "publisher_name": publisher.username if publisher else "",
        "publisher_avatar": publisher.avatar if publisher else "",
    }

    favorite_count = db.query(func.count(Favorite.id)).filter(
        Favorite.target_type == FavoriteType.ROUTE,
        Favorite.target_id == route_id,
    ).scalar() or 0
    user_id = getattr(request.state, "user_id", None)
    is_favorited = False
    is_liked = False
    liked_comment_ids = set()
    if user_id:
        is_favorited = db.query(Favorite.id).filter(
            Favorite.user_id == user_id,
            Favorite.target_type == FavoriteType.ROUTE,
            Favorite.target_id == route_id,
        ).first() is not None
        try:
            is_liked = db.execute(
                text(
                    "SELECT 1 FROM content_likes "
                    "WHERE user_id=:user_id AND target_type='route' AND target_id=:target_id LIMIT 1"
                ),
                {"user_id": user_id, "target_id": route_id},
            ).first() is not None
        except Exception:
            is_liked = False
        if all_comments:
            liked_rows = db.execute(
                text(
                    "SELECT target_id FROM content_likes "
                    "WHERE user_id=:user_id AND target_type='comment'"
                ),
                {"user_id": user_id},
            ).all()
            comment_id_set = {c.id for c in all_comments}
            liked_comment_ids = {int(row[0]) for row in liked_rows if int(row[0]) in comment_id_set}

    reply_map = {}
    for reply in replies:
        reply_map.setdefault(reply.parent_id, []).append(reply)

    def comment_payload(comment: Comment) -> dict:
        return {
            "id": comment.id,
            "user_id": comment.user_id,
            "username": comment_user_map.get(comment.user_id, {}).get("username"),
            "avatar": comment_user_map.get(comment.user_id, {}).get("avatar"),
            "content": comment.content,
            "likes": getattr(comment, "likes", 0) or 0,
            "likes_count": getattr(comment, "likes", 0) or 0,
            "is_liked": comment.id in liked_comment_ids,
            "created_at": to_beijing_time(comment.created_at),
        }

    try:
        waypoints = db.query(RouteWaypoint).filter(RouteWaypoint.route_id == route_id).order_by(
            RouteWaypoint.sequence.asc(), RouteWaypoint.id.asc()
        ).all()
    except Exception:
        # Existing installations can deploy the API before running the optional migration.
        waypoints = []

    images = _split_images(route.images)
    if not images and route.cover_image:
        images = [route.cover_image]
    return success({
        "id": route.id,
        "title": route.title,
        "category": route.category.value if hasattr(route.category, 'value') else route.category,
        "region": route.region,
        "distance": route.distance,
        "elevation": route.elevation,
        "difficulty": route.difficulty.value if hasattr(route.difficulty, 'value') else route.difficulty,
        "season": route.season,
        "description": route.description,
        "supplies": route.supplies,
        "risk_tips": route.risk_tips,
        "cover_image": route.cover_image,
        "images": images,
        "image": images[0] if images else "",
        "status": route.status.value if hasattr(route.status, 'value') else route.status,
        "publisher_id": route.publisher_id,
        "publisher_name": publisher_info["publisher_name"],
        "publisher_avatar": publisher_info["publisher_avatar"],
        "views": route.views,
        "likes": route.likes,
        "likes_count": route.likes,
        "favorites_count": favorite_count,
        "is_liked": is_liked,
        "is_favorited": is_favorited,
        "created_at": to_beijing_time(route.created_at),
        "updated_at": to_beijing_time(route.updated_at),
        "estimated_duration_hours": _estimated_duration_hours(route.distance, route.elevation),
        "freshness_days": _freshness_days(route.updated_at, route.created_at),
        "completeness_score": _route_completeness(route),
        "waypoints": [
            {
                "id": point.id,
                "sequence": point.sequence,
                "name": point.name,
                "latitude": point.latitude,
                "longitude": point.longitude,
                "distance_from_start": point.distance_from_start,
                "elevation": point.elevation,
                "note": point.note or "",
            }
            for point in waypoints
        ],
        "comments": [
            {
                **comment_payload(c),
                "replies": [comment_payload(reply) for reply in reply_map.get(c.id, [])],
            }
            for c in comments
        ],
    })


@router.put("/{route_id}/waypoints")
def replace_route_waypoints(
    route_id: int,
    body: list[WaypointBody],
    request: Request,
    db: Session = Depends(get_db),
):
    """Replace route waypoints as a single atomic edit by owner or admin."""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if route.publisher_id != request.state.user_id and (not user or user.role != UserRole.ADMIN):
        return error(403, "无权修改路线节点")
    try:
        db.query(RouteWaypoint).filter(RouteWaypoint.route_id == route_id).delete(synchronize_session=False)
        for index, item in enumerate(body, start=1):
            db.add(RouteWaypoint(
                route_id=route_id,
                sequence=item.sequence or index,
                name=item.name.strip(),
                latitude=item.latitude,
                longitude=item.longitude,
                distance_from_start=item.distance_from_start,
                elevation=item.elevation,
                note=item.note.strip(),
            ))
        db.commit()
    except Exception as exc:
        db.rollback()
        return error(503, "路线节点功能尚未完成数据库迁移")
    return success({"route_id": route_id, "count": len(body)}, "路线节点已更新")


@router.post("")
@router.post("/")
def create_route(
    body: RouteCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create a route and notify admins for review."""
    # 管理员发布直接通过，无需审核
    user = db.query(User).filter(User.id == request.state.user_id).first()
    is_admin = user and user.role == UserRole.ADMIN

    route = HikingRoute(
        title=body.title,
        category=body.category,
        region=body.region,
        distance=body.distance,
        elevation=body.elevation,
        difficulty=body.difficulty,
        season=body.season,
        description=body.description,
        supplies=body.supplies,
        risk_tips=body.risk_tips,
        cover_image=body.cover_image,
        images=_join_images(body.images),
        publisher_id=request.state.user_id,
        status=RouteStatus.PUBLISHED if is_admin else RouteStatus.PENDING,
    )
    db.add(route)
    db.commit()
    db.refresh(route)

    # 同步ES
    if is_admin:
        try:
            _sync_route_to_es(route)
        except Exception:
            pass

    if not is_admin:
        try:
            admin_ids = [
                user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
            ]
            # 获取发布者用户名
            publisher = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
            if admin_ids:
                create_admin_post_review_notification(
                    db=db,
                    admin_user_ids=admin_ids,
                    post_type="route",
                    post_id=route.id,
                    title="新的路线内容待审核",
                    content=f"用户「{publisher}」发布了路线《{route.title}》，请及时审核。",
                )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create admin route review notification failed: %s", exc)

    return success({"id": route.id}, "发布成功")


@router.get("/my/list")
def my_route_list(request: Request, db: Session = Depends(get_db)):
    """List routes published by the current user, including review status."""
    routes = db.query(HikingRoute).filter(
        HikingRoute.publisher_id == request.state.user_id,
    ).order_by(HikingRoute.created_at.desc()).all()

    return success([
        {
            "id": route.id,
            "title": route.title,
            "category": route.category.value if hasattr(route.category, "value") else route.category,
            "region": route.region,
            "distance": route.distance,
            "elevation": route.elevation,
            "difficulty": route.difficulty.value if hasattr(route.difficulty, "value") else route.difficulty,
            "season": route.season,
            "description": route.description,
            "supplies": route.supplies,
            "risk_tips": route.risk_tips,
            "cover_image": route.cover_image,
            "images": _split_images(route.images),
            "status": route.status.value if hasattr(route.status, "value") else route.status,
            "audit_reason": route.audit_reason,
            "views": route.views or 0,
            "likes": route.likes or 0,
            "created_at": to_beijing_time(route.created_at),
            "updated_at": to_beijing_time(route.updated_at),
        }
        for route in routes
    ])


@router.get("/my/{route_id}")
def my_route_detail(route_id: int, request: Request, db: Session = Depends(get_db)):
    """Get a route owned by the current user for editing, regardless of review status.
    Admins can access any route."""
    route = db.query(HikingRoute).filter(
        HikingRoute.id == route_id,
    ).first()
    if not route:
        return error(404, "路线不存在")

    # Allow publisher or admin
    if route.publisher_id != request.state.user_id:
        user = db.query(User).filter(User.id == request.state.user_id).first()
        if not user or user.role != UserRole.ADMIN:
            return error(403, "无权操作")

    images = _split_images(route.images)
    return success({
        "id": route.id,
        "title": route.title,
        "category": route.category.value if hasattr(route.category, "value") else route.category,
        "region": route.region,
        "distance": route.distance,
        "elevation": route.elevation,
        "difficulty": route.difficulty.value if hasattr(route.difficulty, "value") else route.difficulty,
        "season": route.season,
        "description": route.description,
        "supplies": route.supplies,
        "risk_tips": route.risk_tips,
        "cover_image": route.cover_image,
        "images": images,
        "status": route.status.value if hasattr(route.status, "value") else route.status,
        "audit_reason": route.audit_reason,
        "views": route.views or 0,
        "likes": route.likes or 0,
        "created_at": route.created_at.isoformat() if route.created_at else None,
        "updated_at": route.updated_at.isoformat() if route.updated_at else None,
    })


@router.put("/{route_id}")
def update_route(
    route_id: int,
    body: RouteCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """更新路线（发布者或管理员）"""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    # Allow publisher or admin
    is_admin = False
    if route.publisher_id != request.state.user_id:
        user = db.query(User).filter(User.id == request.state.user_id).first()
        if not user or user.role != UserRole.ADMIN:
            return error(403, "无权修改此路线")
        is_admin = True

    route.title = body.title
    route.category = body.category
    route.region = body.region
    route.distance = body.distance
    route.elevation = body.elevation
    route.difficulty = body.difficulty
    route.season = body.season
    route.description = body.description
    route.supplies = body.supplies
    route.risk_tips = body.risk_tips
    route.cover_image = body.cover_image
    route.images = _join_images(body.images)
    route.updated_at = datetime.utcnow()

    # Admin edits keep current status; user edits go to pending for re-review
    if not is_admin:
        route.status = RouteStatus.PENDING
        route.audit_reason = ""
    route.updated_at = datetime.utcnow()

    db.commit()
    try:
        _sync_route_to_es(route)
    except Exception:
        pass

    if not is_admin:
        try:
            admin_ids = [
                user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
            ]
            publisher = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
            if admin_ids:
                create_admin_post_review_notification(
                    db=db,
                    admin_user_ids=admin_ids,
                    post_type="route",
                    post_id=route.id,
                    title="路线内容重新提交审核",
                    content=f"用户「{publisher}」重新编辑并提交了路线《{route.title}》，请及时审核。",
                )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create admin route re-review notification failed: %s", exc)

    return success({"id": route.id}, "更新成功" if is_admin else "更新成功，等待重新审核")


@router.post("/{route_id}/like")
def like_route(route_id: int, request: Request, db: Session = Depends(get_db)):
    """Toggle like state for a route and notify the publisher on new likes."""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "?????")
    if route.status != RouteStatus.PUBLISHED:
        return error(404, "路线不存在或尚未发布")

    like_params = {"user_id": request.state.user_id, "target_id": route_id}
    existing = db.execute(
        text(
            "SELECT id FROM content_likes "
            "WHERE user_id = :user_id AND target_type = 'route' AND target_id = :target_id "
            "LIMIT 1"
        ),
        like_params,
    ).first()

    if existing:
        db.execute(
            text(
                "DELETE FROM content_likes "
                "WHERE user_id = :user_id AND target_type = 'route' AND target_id = :target_id"
            ),
            like_params,
        )
        route.likes = max(0, (route.likes or 0) - 1)
        db.commit()
        try:
            _sync_route_to_es(route)
        except Exception:
            pass
        return success({"likes": route.likes or 0, "is_liked": False}, "\u5df2\u53d6\u6d88\u70b9\u8d5e")

    db.execute(
        text(
            "INSERT INTO content_likes (user_id, target_type, target_id) "
            "VALUES (:user_id, 'route', :target_id)"
        ),
        like_params,
    )

    route.likes = (route.likes or 0) + 1
    db.commit()
    try:
        _sync_route_to_es(route)
    except Exception:
        pass

    if route.publisher_id and route.publisher_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=route.publisher_id,
                event="like",
                target_type="route",
                target_id=route.id,
                title="路线收到点赞",
                content=f"您发布的路线《{route.title}》收到了新的点赞。",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create route like notification failed: %s", exc)

    return success({"likes": route.likes, "is_liked": True}, "\u70b9\u8d5e\u6210\u529f")


@router.post("/{route_id}/comment")
def comment_route(
    route_id: int,
    body: CommentBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """评论路线"""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    if route.status != RouteStatus.PUBLISHED:
        return error(404, "路线不存在或尚未发布")

    comment = Comment(
        user_id=request.state.user_id,
        target_type=CommentType.ROUTE,
        target_id=route_id,
        parent_id=body.parent_id,
        content=body.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    if route.publisher_id and route.publisher_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=route.publisher_id,
                event="comment",
                target_type="route",
                target_id=route.id,
                title="\u8def\u7ebf\u6536\u5230\u8bc4\u8bba",
                content=f"\u60a8\u53d1\u5e03\u7684\u8def\u7ebf\u300a{route.title}\u300b\u6536\u5230\u4e86\u65b0\u8bc4\u8bba\uff1a{body.content[:50]}",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create route comment notification failed: %s", exc)

    return success({
        "id": comment.id,
        "content": comment.content,
        "created_at": to_beijing_time(comment.created_at),
    }, "评论成功")


@router.post("/{route_id}/comment/{comment_id}/reply")
def reply_route_comment(
    route_id: int,
    comment_id: int,
    body: CommentBody,
    request: Request,
    db: Session = Depends(get_db),
):
    parent = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.target_type == CommentType.ROUTE,
        Comment.target_id == route_id,
    ).first()
    if not parent:
        return error(404, "评论不存在")

    route = db.query(HikingRoute).filter(
        HikingRoute.id == route_id,
        HikingRoute.status == RouteStatus.PUBLISHED,
    ).first()
    if not route:
        return error(404, "路线不存在或尚未发布")

    reply = Comment(
        user_id=request.state.user_id,
        target_type=CommentType.ROUTE,
        target_id=route_id,
        parent_id=comment_id,
        content=body.content,
    )
    db.add(reply)
    db.commit()
    db.refresh(reply)

    if parent.user_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=parent.user_id,
                event="comment",
                target_type="route",
                target_id=route_id,
                title="评论收到回复",
                content=f"您在路线《{route.title}》下的评论收到了回复：{body.content[:50]}",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create route reply notification failed: %s", exc)

    reply_user = db.query(User.username, User.avatar).filter(User.id == request.state.user_id).first()
    return success({
        "id": reply.id,
        "user_id": reply.user_id,
        "username": reply_user.username if reply_user else None,
        "avatar": reply_user.avatar if reply_user else None,
        "content": reply.content,
        "likes": 0,
        "likes_count": 0,
        "is_liked": False,
        "created_at": to_beijing_time(reply.created_at),
    }, "回复成功")


@router.post("/comments/{comment_id}/like")
def like_route_comment(comment_id: int, request: Request, db: Session = Depends(get_db)):
    comment = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.target_type == CommentType.ROUTE,
    ).first()
    if not comment:
        return error(404, "评论不存在")
    if not hasattr(comment, "likes"):
        return error(400, "评论点赞字段尚未初始化")

    route = db.query(HikingRoute).filter(
        HikingRoute.id == comment.target_id,
        HikingRoute.status == RouteStatus.PUBLISHED,
    ).first()
    if not route:
        return error(404, "路线不存在或尚未发布")

    like_params = {"user_id": request.state.user_id, "target_id": comment_id}
    existing = db.execute(
        text(
            "SELECT id FROM content_likes "
            "WHERE user_id=:user_id AND target_type='comment' AND target_id=:target_id LIMIT 1"
        ),
        like_params,
    ).first()
    if existing:
        db.execute(
            text(
                "DELETE FROM content_likes "
                "WHERE user_id=:user_id AND target_type='comment' AND target_id=:target_id"
            ),
            like_params,
        )
        comment.likes = max(0, (getattr(comment, "likes", 0) or 0) - 1)
        db.commit()
        return success({"likes": comment.likes or 0, "is_liked": False}, "已取消点赞")

    db.execute(
        text(
            "INSERT INTO content_likes (user_id, target_type, target_id) "
            "VALUES (:user_id, 'comment', :target_id)"
        ),
        like_params,
    )
    comment.likes = (getattr(comment, "likes", 0) or 0) + 1
    db.commit()
    if comment.user_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=comment.user_id,
                event="like",
                target_type="route",
                target_id=comment.target_id,
                title="评论收到点赞",
                content=f"您在路线《{route.title}》下的评论收到了新的点赞。",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create route comment like notification failed: %s", exc)
    return success({"likes": comment.likes or 0, "is_liked": True}, "点赞成功")


@router.put("/{route_id}/status")
def toggle_route_status(
    route_id: int,
    request: Request,
    db: Session = Depends(get_db),
    status: str = Query(...),
):
    """下线/上线路线（发布者或管理员），非管理员重新上线需审核"""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")

    # 验证权限
    is_admin = False
    if route.publisher_id != request.state.user_id:
        user = db.query(User).filter(User.id == request.state.user_id).first()
        if not user or user.role != UserRole.ADMIN:
            return error(403, "无权操作")
        is_admin = True

    if status == "offline":
        route.status = RouteStatus.OFFLINE
        db.commit()
        try:
            _sync_route_to_es(route)
        except Exception:
            pass
        return success(msg="已下线")

    elif status == "published":
        if is_admin:
            route.status = RouteStatus.PUBLISHED
            db.commit()
            try:
                _sync_route_to_es(route)
            except Exception:
                pass
            return success(msg="已上线")
        else:
            # 非管理员重新上线需要审核
            route.status = RouteStatus.PENDING
            route.audit_reason = ""
            db.commit()
            try:
                _sync_route_to_es(route)
            except Exception:
                pass
            # 通知管理员审核
            try:
                admin_ids = [
                    user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
                ]
                publisher = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
                if admin_ids:
                    create_admin_post_review_notification(
                        db=db,
                        admin_user_ids=admin_ids,
                        post_type="route",
                        post_id=route.id,
                        title="路线重新上线待审核",
                        content=f"用户「{publisher}」重新上线了路线《{route.title}》，请及时审核。",
                    )
            except Exception as exc:
                import logging
                logging.getLogger(__name__).warning("Create admin route re-online notification failed: %s", exc)
            return success(msg="已提交重新上线申请，等待审核")

    else:
        return error(400, "无效状态值，可选: offline/published")
