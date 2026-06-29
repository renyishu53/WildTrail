"""
徒步搭子路由 - 搜索、发布、申请、审核
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, Request, HTTPException, Query
from pydantic import BaseModel, field_validator
from typing import Literal
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from models import get_db
from models.buddy import (
    HikingBuddy,
    BuddyApplication,
    BuddyStatus,
    ApplicationStatus,
)
from models.user import User, UserRole
from models.favorite import Comment, CommentType
from utils.response import success, error, paginate, to_beijing_time, unique_by_id
from services.es_service import search as es_search, sync_document, delete_document
from services.notification_service import (
    create_buddy_application_notification,
    create_admin_post_review_notification,
    create_post_interaction_notification,
)
from elasticsearch import ApiError

router = APIRouter(prefix="/api/buddy", tags=["徒步搭子"])


# ─── 请求体模型 ───────────────────────────────────────────

class BuddyCreateBody(BaseModel):
    route_id: int | None = None
    custom_route: str = ""
    departure_date: str  # YYYY-MM-DD
    fitness_level: Literal["beginner", "medium", "intense"] = "medium"
    recruit_count: int = 2
    description: str = ""

    @field_validator("route_id", mode="before")
    @classmethod
    def normalize_route_id(cls, value):
        if value in ("", None):
            return None
        return value


class ApplyBody(BaseModel):
    experience: str = ""
    equipment: str = ""
    phone: str = ""

    @field_validator("phone")
    @classmethod
    def phone_required(cls, value):
        if not value or not value.strip():
            raise ValueError("电话号码为必填项")
        return value.strip()


class CommentBody(BaseModel):
    content: str


# ─── ES同步辅助 ───────────────────────────────────────────

def _sync_buddy_to_es(buddy: HikingBuddy) -> None:
    """同步搭子到ES"""
    doc = {
        "id": buddy.id,
        "route_id": buddy.route_id,
        "custom_route": buddy.custom_route,
        "departure_date": buddy.departure_date.isoformat() if buddy.departure_date else None,
        "fitness_level": buddy.fitness_level.value if hasattr(buddy.fitness_level, 'value') else buddy.fitness_level,
        "recruit_count": buddy.recruit_count,
        "description": buddy.description,
        "publisher_id": buddy.publisher_id,
        "status": buddy.status.value if hasattr(buddy.status, 'value') else buddy.status,
        "created_at": buddy.created_at.isoformat() if buddy.created_at else None,
        "updated_at": buddy.updated_at.isoformat() if buddy.updated_at else None,
    }
    if buddy.status == BuddyStatus.RECRUITING:
        sync_document("hiking_buddies", buddy.id, doc)
    else:
        delete_document("hiking_buddies", buddy.id)


def _refresh_expired_buddies(db: Session) -> None:
    today = date.today()
    expired = db.query(HikingBuddy).filter(
        HikingBuddy.status == BuddyStatus.RECRUITING,
        HikingBuddy.departure_date < today,
    ).all()
    for buddy in expired:
        buddy.status = BuddyStatus.COMPLETED
        try:
            _sync_buddy_to_es(buddy)
        except Exception:
            pass
    if expired:
        db.commit()


def _application_stats(db: Session, buddy_ids: list[int]) -> dict[int, dict[str, int]]:
    if not buddy_ids:
        return {}
    rows = db.query(
        BuddyApplication.buddy_id,
        BuddyApplication.status,
        func.count(BuddyApplication.id),
    ).filter(
        BuddyApplication.buddy_id.in_(buddy_ids),
    ).group_by(BuddyApplication.buddy_id, BuddyApplication.status).all()

    stats: dict[int, dict[str, int]] = {}
    for buddy_id, status, count in rows:
        status_value = status.value if hasattr(status, "value") else str(status)
        item = stats.setdefault(
            buddy_id,
            {"applicant_count": 0, "approved_count": 0, "pending_count": 0, "rejected_count": 0},
        )
        item["applicant_count"] += count
        if status_value == ApplicationStatus.APPROVED.value:
            item["approved_count"] = count
        elif status_value == ApplicationStatus.PENDING.value:
            item["pending_count"] = count
        elif status_value == ApplicationStatus.REJECTED.value:
            item["rejected_count"] = count
    return stats


def _empty_application_stats() -> dict[str, int]:
    return {"applicant_count": 0, "approved_count": 0, "pending_count": 0, "rejected_count": 0}


# ─── 接口 ─────────────────────────────────────────────────

@router.get("")
def search_buddies(
    keyword: str = Query(default=""),
    fitness_level: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Search recruiting buddies from DB so newly published posts survive refresh."""
    _refresh_expired_buddies(db)
    query = db.query(HikingBuddy).filter(HikingBuddy.status.in_([BuddyStatus.RECRUITING, BuddyStatus.FULL, BuddyStatus.COMPLETED]))
    if fitness_level:
        query = query.filter(HikingBuddy.fitness_level == fitness_level)

    rows = query.order_by(HikingBuddy.created_at.desc(), HikingBuddy.id.desc()).all()
    keyword_text = keyword.strip().lower()

    # 批量查询收藏数
    buddy_ids = [b.id for b in rows]
    app_stats = _application_stats(db, buddy_ids)
    favorite_counts = {}
    if buddy_ids:
        frows = db.execute(
            text(
                "SELECT target_id, COUNT(*) FROM favorites "
                "WHERE target_type = 'buddy' AND target_id IN :ids "
                "GROUP BY target_id"
            ),
            {"ids": tuple(buddy_ids)},
        ).fetchall()
        favorite_counts = {row[0]: row[1] for row in frows}

    items = []
    for buddy in rows:
        item = {
            "id": buddy.id,
            "route_id": buddy.route_id,
            "custom_route": buddy.custom_route,
            "departure_date": buddy.departure_date.isoformat() if buddy.departure_date else None,
            "fitness_level": buddy.fitness_level.value if hasattr(buddy.fitness_level, "value") else buddy.fitness_level,
            "recruit_count": buddy.recruit_count,
            "description": buddy.description,
            "publisher_id": buddy.publisher_id,
            "status": buddy.status.value if hasattr(buddy.status, "value") else buddy.status,
            "likes": buddy.likes or 0,
            "favorites_count": favorite_counts.get(buddy.id, 0),
            "views": buddy.views or 0,
            "created_at": to_beijing_time(buddy.created_at),
            **app_stats.get(buddy.id, _empty_application_stats()),
        }
        haystack = f"{item.get('custom_route') or ''} {item.get('description') or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        items.append(item)

    items = unique_by_id(items)
    total = len(items)
    start_idx = (page - 1) * page_size
    return paginate(items[start_idx:start_idx + page_size], total, page, page_size)


@router.post("")
@router.post("/")
def create_buddy(
    body: BuddyCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """发布徒步搭子招募"""
    # 管理员发布无需通知
    user = db.query(User).filter(User.id == request.state.user_id).first()
    is_admin = user and user.role == UserRole.ADMIN

    try:
        departure_date = datetime.strptime(body.departure_date, "%Y-%m-%d").date()
    except ValueError:
        return error(400, "出发日期格式应为 YYYY-MM-DD")

    buddy = HikingBuddy(
        route_id=body.route_id,
        custom_route=body.custom_route,
        departure_date=departure_date,
        fitness_level=body.fitness_level,
        recruit_count=body.recruit_count,
        description=body.description,
        publisher_id=request.state.user_id,
        status=BuddyStatus.RECRUITING if is_admin else BuddyStatus.PENDING,
    )
    db.add(buddy)
    db.commit()
    db.refresh(buddy)

    if not is_admin:
        try:
            admin_ids = [
                user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
            ]
            if admin_ids:
                create_admin_post_review_notification(
                    db=db,
                    admin_user_ids=admin_ids,
                    post_type="buddy",
                    post_id=buddy.id,
                    title="新的搭子招募待关注",
                    content=f"用户发布了搭子招募《{buddy.custom_route or '关联路线'}》，请及时查看。",
                )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create admin buddy review notification failed: %s", exc)

    try:
        _sync_buddy_to_es(buddy)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Sync buddy to ES failed: %s", exc)

    return success({"id": buddy.id}, "发布成功，等待管理员审核" if not is_admin else "发布成功")


@router.get("/my/list")
def my_buddies(request: Request, db: Session = Depends(get_db)):
    """鎴戜笂鐨勫彂甯冨拰鐢宠"""
    _refresh_expired_buddies(db)
    my_posts = db.query(HikingBuddy).filter(
        HikingBuddy.publisher_id == request.state.user_id,
    ).order_by(HikingBuddy.created_at.desc()).all()

    my_applications = db.query(BuddyApplication).filter(
        BuddyApplication.applicant_id == request.state.user_id,
    ).order_by(BuddyApplication.created_at.desc()).all()

    post_stats = _application_stats(db, [b.id for b in my_posts])

    return success({
        "posts": [
            {
                "id": b.id,
                "route_id": b.route_id,
                "custom_route": b.custom_route,
                "departure_date": b.departure_date.isoformat() if b.departure_date else None,
                "fitness_level": b.fitness_level.value if hasattr(b.fitness_level, 'value') else b.fitness_level,
                "recruit_count": b.recruit_count,
                "status": b.status.value if hasattr(b.status, 'value') else b.status,
                "created_at": to_beijing_time(b.created_at),
                **post_stats.get(b.id, _empty_application_stats()),
            }
            for b in my_posts
        ],
        "applications": [
            {
                "id": a.id,
                "buddy_id": a.buddy_id,
                "intro": a.intro,
                "status": a.status.value if hasattr(a.status, 'value') else a.status,
                "created_at": to_beijing_time(a.created_at),
            }
            for a in my_applications
        ],
    })


@router.get("/{buddy_id}")
def get_buddy(buddy_id: int, request: Request, db: Session = Depends(get_db)):
    """Get buddy detail with comments."""
    _refresh_expired_buddies(db)
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子不存在")

    # 非PUBLISHED状态（PENDING/REJECTED等）仅发布者和管理员可见
    user_id = getattr(request.state, "user_id", None)
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    is_admin = user and user.role == UserRole.ADMIN
    is_publisher = user_id and buddy.publisher_id == user_id
    if buddy.status != BuddyStatus.RECRUITING and buddy.status != BuddyStatus.FULL and not is_admin and not is_publisher:
        return error(404, "搭子不存在")

    # 增加浏览量
    buddy.views = (buddy.views or 0) + 1
    db.commit()

    comments = db.query(Comment).filter(
        Comment.target_type == CommentType.BUDDY,
        Comment.target_id == buddy_id,
        Comment.parent_id == None,
    ).order_by(Comment.created_at.desc()).all()
    user_ids = [buddy.publisher_id] + [comment.user_id for comment in comments]
    users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(user_ids)).all()
    user_map = {
        user.id: {"username": user.username, "avatar": user.avatar}
        for user in users
    }
    publisher = user_map.get(buddy.publisher_id, {})
    is_liked = False
    if user_id:
        is_liked = db.execute(
            text(
                "SELECT 1 FROM content_likes "
                "WHERE user_id = :user_id AND target_type = 'buddy' AND target_id = :target_id "
                "LIMIT 1"
            ),
            {"user_id": user_id, "target_id": buddy_id},
        ).first() is not None

    # 查询已通过申请人数
    app_stats = _application_stats(db, [buddy_id]).get(buddy_id, _empty_application_stats())

    # 查询当前用户是否已申请
    has_applied = False
    apply_status = None
    if user_id:
        user_app = db.query(BuddyApplication).filter(
            BuddyApplication.buddy_id == buddy_id,
            BuddyApplication.applicant_id == user_id,
        ).first()
        if user_app:
            has_applied = True
            apply_status = user_app.status.value if hasattr(user_app.status, 'value') else user_app.status

    # 查询评论的回复
    comment_ids = [c.id for c in comments]
    reply_map = {}
    if comment_ids:
        replies = db.query(Comment).filter(
            Comment.target_type == CommentType.BUDDY,
            Comment.parent_id.in_(comment_ids),
        ).order_by(Comment.created_at.asc()).all()
        reply_user_ids = [r.user_id for r in replies]
        all_user_ids = list(set(user_ids + reply_user_ids))
        all_users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(all_user_ids)).all()
        all_user_map = {u.id: {"username": u.username, "avatar": u.avatar} for u in all_users}
        for r in replies:
            reply_map.setdefault(r.parent_id, []).append({
                "id": r.id,
                "user_id": r.user_id,
                "username": all_user_map.get(r.user_id, {}).get("username"),
                "avatar": all_user_map.get(r.user_id, {}).get("avatar"),
                "content": r.content,
                "created_at": to_beijing_time(r.created_at),
            })

    return success({
        "id": buddy.id,
        "route_id": buddy.route_id,
        "custom_route": buddy.custom_route,
        "departure_date": buddy.departure_date.isoformat() if buddy.departure_date else None,
        "fitness_level": buddy.fitness_level.value if hasattr(buddy.fitness_level, 'value') else buddy.fitness_level,
        "recruit_count": buddy.recruit_count,
        "description": buddy.description,
        "publisher_id": buddy.publisher_id,
        "username": publisher.get("username"),
        "avatar": publisher.get("avatar"),
        "status": buddy.status.value if hasattr(buddy.status, 'value') else buddy.status,
        "likes": getattr(buddy, "likes", 0) or 0,
        "likes_count": getattr(buddy, "likes", 0) or 0,
        "is_liked": is_liked,
        "views": buddy.views or 0,
        **app_stats,
        "has_applied": has_applied,
        "apply_status": apply_status,
        "created_at": to_beijing_time(buddy.created_at),
        "comments": [
            {
                "id": comment.id,
                "user_id": comment.user_id,
                "username": user_map.get(comment.user_id, {}).get("username"),
                "avatar": user_map.get(comment.user_id, {}).get("avatar"),
                "content": comment.content,
                "created_at": to_beijing_time(comment.created_at),
                "replies": reply_map.get(comment.id, []),
            }
            for comment in comments
        ],
    })


@router.post("/{buddy_id}/like")
def like_buddy(buddy_id: int, request: Request, db: Session = Depends(get_db)):
    """Toggle like state for a buddy recruitment and notify the publisher on new likes."""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "?????")

    if not hasattr(buddy, "likes"):
        return error(400, "???????????????????????")

    like_params = {"user_id": request.state.user_id, "target_id": buddy_id}
    existing = db.execute(
        text(
            "SELECT id FROM content_likes "
            "WHERE user_id = :user_id AND target_type = 'buddy' AND target_id = :target_id "
            "LIMIT 1"
        ),
        like_params,
    ).first()

    if existing:
        db.execute(
            text(
                "DELETE FROM content_likes "
                "WHERE user_id = :user_id AND target_type = 'buddy' AND target_id = :target_id"
            ),
            like_params,
        )
        buddy.likes = max(0, (buddy.likes or 0) - 1)
        db.commit()
        return success({"likes": buddy.likes or 0, "is_liked": False}, "\u5df2\u53d6\u6d88\u70b9\u8d5e")

    db.execute(
        text(
            "INSERT INTO content_likes (user_id, target_type, target_id) "
            "VALUES (:user_id, 'buddy', :target_id)"
        ),
        like_params,
    )
    buddy.likes = (buddy.likes or 0) + 1
    db.commit()

    if buddy.publisher_id and buddy.publisher_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=buddy.publisher_id,
                event="like",
                target_type="buddy",
                target_id=buddy.id,
                title="搭子招募收到点赞",
                content=f"您发布的搭子招募《{buddy.custom_route or '????'}》收到了新的点赞。",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create buddy like notification failed: %s", exc)

    return success({"likes": buddy.likes, "is_liked": True}, "????")


@router.post("/{buddy_id}/comment")
def comment_buddy(
    buddy_id: int,
    body: CommentBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """Comment on a buddy recruitment and notify the publisher."""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "?????")

    comment = Comment(
        user_id=request.state.user_id,
        target_type=CommentType.BUDDY,
        target_id=buddy_id,
        content=body.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    if buddy.publisher_id and buddy.publisher_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=buddy.publisher_id,
                event="comment",
                target_type="buddy",
                target_id=buddy.id,
                title="搭子招募收到评论",
                content=f"您发布的搭子招募《{buddy.custom_route or '????'}》收到了新评论：{body.content[:50]}",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create buddy comment notification failed: %s", exc)

    return success({
        "id": comment.id,
        "content": comment.content,
        "created_at": to_beijing_time(comment.created_at),
    }, "评论成功")


@router.post("/{buddy_id}/comment/{comment_id}/reply")
def reply_comment(
    buddy_id: int,
    comment_id: int,
    body: CommentBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """回复评论"""
    parent = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.target_type == CommentType.BUDDY,
        Comment.target_id == buddy_id,
    ).first()
    if not parent:
        return error(404, "评论不存在")

    reply = Comment(
        user_id=request.state.user_id,
        target_type=CommentType.BUDDY,
        target_id=buddy_id,
        parent_id=comment_id,
        content=body.content,
    )
    db.add(reply)
    db.commit()
    db.refresh(reply)

    from models.user import User
    reply_user = db.query(User.username, User.avatar).filter(User.id == request.state.user_id).first()

    return success({
        "id": reply.id,
        "user_id": reply.user_id,
        "username": reply_user.username if reply_user else None,
        "avatar": reply_user.avatar if reply_user else None,
        "content": reply.content,
        "created_at": to_beijing_time(reply.created_at),
    }, "回复成功")


@router.post("/{buddy_id}/apply")
def apply_buddy(
    buddy_id: int,
    body: ApplyBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """申请加入组队"""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子不存在")

    # 不能申请自己的
    if buddy.publisher_id == request.state.user_id:
        return error(400, "不能申请自己发布的招募")

    # 检查是否已申请
    existing = db.query(BuddyApplication).filter(
        BuddyApplication.buddy_id == buddy_id,
        BuddyApplication.applicant_id == request.state.user_id,
    ).first()
    if existing:
        return error(400, "已申请过，请勿重复申请")

    if buddy.status != BuddyStatus.RECRUITING or (buddy.departure_date and buddy.departure_date < date.today()):
        return error(400, "招募已结束，暂不能申请")

    application = BuddyApplication(
        buddy_id=buddy_id,
        applicant_id=request.state.user_id,
        intro=body.experience + "\n---\n" + body.equipment,
        experience=body.experience,
        equipment=body.equipment,
        phone=body.phone,
        status=ApplicationStatus.PENDING,
    )
    db.add(application)
    db.commit()
    db.refresh(application)

    try:
        applicant_name = db.query(User.username).filter(User.id == request.state.user_id).scalar() or "用户"
        create_buddy_application_notification(
            db=db,
            user_id=buddy.publisher_id,
            buddy_id=buddy_id,
            status=ApplicationStatus.PENDING.value,
            title="新的搭子申请",
            content=f"{applicant_name} 申请加入《{buddy.custom_route or '徒步搭子'}》，请前往个人中心的我的搭子进行审核。",
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Create buddy owner application notification failed: %s", exc)

    return success({"id": application.id}, "申请已提交")


@router.get("/{buddy_id}/applicants")
def list_applicants(
    buddy_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """查看申请者列表（仅发布者）"""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子不存在")
    if buddy.publisher_id != request.state.user_id:
        return error(403, "无权查看")

    applications = db.query(BuddyApplication).filter(
        BuddyApplication.buddy_id == buddy_id,
    ).order_by(BuddyApplication.created_at.desc()).all()

    from models.user import User
    return success([
        {
            "id": a.id,
            "buddy_id": a.buddy_id,
            "applicant_id": a.applicant_id,
            "user_id": a.applicant_id,
            "username": db.query(User.username).filter(User.id == a.applicant_id).scalar(),
            "intro": a.intro,
            "experience": a.experience or "",
            "equipment": a.equipment or "",
            "phone": a.phone or "",
            "status": a.status.value if hasattr(a.status, 'value') else a.status,
            "created_at": to_beijing_time(a.created_at),
        }
        for a in applications
    ])


@router.put("/{buddy_id}/applicants/{uid}")
def handle_application(
    buddy_id: int,
    uid: int,
    request: Request,
    action: str = Query(...),
    db: Session = Depends(get_db),
):
    """处理申请（approve/reject，仅发布者）"""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子不存在")
    if buddy.publisher_id != request.state.user_id:
        return error(403, "无权操作")

    application = db.query(BuddyApplication).filter(
        BuddyApplication.id == uid,
        BuddyApplication.buddy_id == buddy_id,
    ).first()
    if not application:
        application = db.query(BuddyApplication).filter(
            BuddyApplication.applicant_id == uid,
            BuddyApplication.buddy_id == buddy_id,
        ).first()
    if not application:
        return error(404, "申请不存在")

    if action == "approve":
        application.status = ApplicationStatus.APPROVED
        auto_rejected_applications = []
        if buddy.recruit_count is not None and buddy.recruit_count > 0:
            buddy.recruit_count -= 1
            if buddy.recruit_count == 0:
                buddy.status = BuddyStatus.FULL
                auto_rejected_applications = db.query(BuddyApplication).filter(
                    BuddyApplication.buddy_id == buddy_id,
                    BuddyApplication.status == ApplicationStatus.PENDING,
                    BuddyApplication.id != application.id,
                ).all()
                for pending_application in auto_rejected_applications:
                    pending_application.status = ApplicationStatus.REJECTED
                _sync_buddy_to_es(buddy)
        db.commit()
        
        # 发送通知给申请者
        try:
            create_buddy_application_notification(
                db=db,
                user_id=application.applicant_id,
                buddy_id=buddy_id,
                status=ApplicationStatus.APPROVED.value,
                title="搭子申请已通过",
                content=f"您申请加入的「{buddy.custom_route or '徒步搭子'}」已通过审核，请及时联系发布者。",
            )
            for rejected_application in auto_rejected_applications:
                create_buddy_application_notification(
                    db=db,
                    user_id=rejected_application.applicant_id,
                    buddy_id=buddy_id,
                    status=ApplicationStatus.REJECTED.value,
                    title="搭子申请已拒绝",
                    content=f"您申请加入的《{buddy.custom_route or '徒步搭子'}》因名额已满未通过审核。",
                )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"发送搭子申请通知失败: {e}")
        
        return success(msg="已批准")

    elif action == "reject":
        application.status = ApplicationStatus.REJECTED
        db.commit()
        
        # 发送通知给申请者
        try:
            create_buddy_application_notification(
                db=db,
                user_id=application.applicant_id,
                buddy_id=buddy_id,
                status=ApplicationStatus.REJECTED.value,
                title="搭子申请已拒绝",
                content=f"您申请加入的「{buddy.custom_route or '徒步搭子'}」未通过审核。",
            )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"发送搭子申请通知失败: {e}")
        
        return success(msg="已拒绝")

    return error(400, "action参数必须为approve或reject")


@router.post("/expire-check")
def expire_check(db: Session = Depends(get_db)):
    """将已过出发日期的招募标记为已完成"""
    buddies = db.query(HikingBuddy).filter(
        HikingBuddy.status == BuddyStatus.RECRUITING,
    ).all()

    today = date.today()
    count = 0
    for buddy in buddies:
        if buddy.departure_date and buddy.departure_date < today:
            buddy.status = BuddyStatus.COMPLETED
            _sync_buddy_to_es(buddy)
            count += 1

    db.commit()
    return success({"expired_count": count}, f"已标记{count}条过期招募")


@router.delete("/{buddy_id}")
def delete_buddy(buddy_id: int, request: Request, db: Session = Depends(get_db)):
    """删除搭子招募（仅发布者可操作）"""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子招募不存在")
    if buddy.publisher_id != request.state.user_id:
        return error(403, "无权删除")

    # 删除相关申请记录
    db.query(BuddyApplication).filter(
        BuddyApplication.buddy_id == buddy_id,
    ).delete(synchronize_session=False)

    # 删除相关收藏
    from models.favorite import Favorite, FavoriteType
    db.query(Favorite).filter(
        Favorite.target_type == FavoriteType.BUDDY,
        Favorite.target_id == buddy_id,
    ).delete(synchronize_session=False)

    db.delete(buddy)
    db.commit()

    try:
        delete_document("hiking_buddies", buddy_id)
    except Exception:
        pass

    return success(msg="删除成功")


@router.put("/{buddy_id}")
def update_buddy(
    buddy_id: int,
    body: BuddyCreateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """编辑搭子招募（仅发布者，驳回/取消后可重新编辑提交审核）"""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "搭子招募不存在")
    if buddy.publisher_id != request.state.user_id:
        return error(403, "无权编辑")

    editable_statuses = [BuddyStatus.CANCELLED, BuddyStatus.PENDING]
    if buddy.status not in editable_statuses:
        return error(400, "当前状态不允许编辑，仅可编辑已驳回或审核中的搭子")

    try:
        departure_date = datetime.strptime(body.departure_date, "%Y-%m-%d").date()
    except ValueError:
        return error(400, "出发日期格式应为 YYYY-MM-DD")

    buddy.route_id = body.route_id
    buddy.custom_route = body.custom_route
    buddy.departure_date = departure_date
    buddy.fitness_level = body.fitness_level
    buddy.recruit_count = body.recruit_count
    buddy.description = body.description
    buddy.status = BuddyStatus.PENDING
    db.commit()
    db.refresh(buddy)

    # 通知管理员有新待审核搭子
    try:
        admin_ids = [
            user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()
        ]
        if admin_ids:
            create_admin_post_review_notification(
                db=db,
                admin_user_ids=admin_ids,
                post_type="buddy",
                post_id=buddy.id,
                title="搭子招募重新提交审核",
                content=f"用户重新编辑并提交了搭子招募《{buddy.custom_route or '关联路线'}》，请及时查看。",
            )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Create admin buddy review notification failed: %s", exc)

    return success({"id": buddy.id}, "编辑成功，等待管理员审核")
