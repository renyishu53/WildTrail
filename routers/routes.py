"""
徒步路线路由 - 搜索、详情、创建、点赞、评论
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Request, HTTPException, Query
from pydantic import BaseModel
from typing import Literal
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from models import get_db
from models.route import HikingRoute, RouteStatus
from models.favorite import Comment, CommentType, Favorite, FavoriteType
from models.user import User, UserRole
from utils.response import success, error, paginate, to_beijing_time, unique_by_id, unique_by_fields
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
        "created_at": to_beijing_time(route.created_at),
        "updated_at": to_beijing_time(route.updated_at),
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
        }
        haystack = f"{item.get('title') or ''} {item.get('region') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_fields(unique_by_id(items), ("title", "region", "distance", "elevation"))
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
    route.views = (route.views or 0) + 1
    db.commit()

    # 获取评论
    comments = db.query(Comment).filter(
        Comment.target_type == CommentType.ROUTE,
        Comment.target_id == route_id,
    ).order_by(Comment.created_at.desc()).all()
    comment_user_ids = [c.user_id for c in comments]
    comment_users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(comment_user_ids)).all() if comment_user_ids else []
    comment_user_map = {
        user.id: {"username": user.username, "avatar": user.avatar}
        for user in comment_users
    }
    favorite_count = db.query(func.count(Favorite.id)).filter(
        Favorite.target_type == FavoriteType.ROUTE,
        Favorite.target_id == route_id,
    ).scalar() or 0
    user_id = getattr(request.state, "user_id", None)
    is_favorited = False
    is_liked = False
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
        "views": route.views,
        "likes": route.likes,
        "likes_count": route.likes,
        "favorites_count": favorite_count,
        "is_liked": is_liked,
        "is_favorited": is_favorited,
        "created_at": to_beijing_time(route.created_at),
        "comments": [
            {
                "id": c.id,
                "user_id": c.user_id,
                "username": comment_user_map.get(c.user_id, {}).get("username"),
                "avatar": comment_user_map.get(c.user_id, {}).get("avatar"),
                "content": c.content,
                "created_at": to_beijing_time(c.created_at),
            }
            for c in comments
        ],
    })


@router.post("")
@router.post("/")
def create_route(
    body: RouteCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create a route and notify admins for review."""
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
        status=RouteStatus.PENDING,
    )
    db.add(route)
    db.commit()
    db.refresh(route)

    try:
        admin_ids = [
            user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
        ]
        if admin_ids:
            create_admin_post_review_notification(
                db=db,
                admin_user_ids=admin_ids,
                post_type="route",
                post_id=route.id,
                title="新的路线内容待审核",
                content=f"用户发布了路线《{route.title}》，请及时审核。",
            )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Create admin route review notification failed: %s", exc)

    return success({"id": route.id}, "?????????")


@router.put("/{route_id}")
def update_route(
    route_id: int,
    body: RouteCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """更新自己的路线"""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "路线不存在")
    if route.publisher_id != request.state.user_id:
        return error(403, "无权修改此路线")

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
    route.status = RouteStatus.PENDING
    route.updated_at = datetime.utcnow()

    db.commit()

    return success({"id": route.id}, "更新成功，等待重新审核")


@router.post("/{route_id}/like")
def like_route(route_id: int, request: Request, db: Session = Depends(get_db)):
    """Like a route and notify the publisher."""
    route = db.query(HikingRoute).filter(HikingRoute.id == route_id).first()
    if not route:
        return error(404, "?????")

    inserted = False
    try:
        result = db.execute(
            text(
                "INSERT IGNORE INTO content_likes (user_id, target_type, target_id) "
                "VALUES (:user_id, 'route', :target_id)"
            ),
            {"user_id": request.state.user_id, "target_id": route_id},
        )
        inserted = (result.rowcount or 0) > 0
    except Exception:
        inserted = True

    if not inserted:
        return success({"likes": route.likes or 0, "is_liked": True}, "\u5df2\u70b9\u8d5e")

    route.likes = (route.likes or 0) + 1
    db.commit()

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

    comment = Comment(
        user_id=request.state.user_id,
        target_type=CommentType.ROUTE,
        target_id=route_id,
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
