"""
徒步搭子路由 - 搜索、发布、申请、审核
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, Request, HTTPException, Query
from pydantic import BaseModel, field_validator
from typing import Literal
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
    intro: str = ""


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
        "created_at": to_beijing_time(buddy.created_at),
        "updated_at": to_beijing_time(buddy.updated_at),
    }
    if buddy.status == BuddyStatus.RECRUITING:
        sync_document("hiking_buddies", buddy.id, doc)
    else:
        delete_document("hiking_buddies", buddy.id)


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
    query = db.query(HikingBuddy).filter(HikingBuddy.status == BuddyStatus.RECRUITING)
    if fitness_level:
        query = query.filter(HikingBuddy.fitness_level == fitness_level)

    rows = query.order_by(HikingBuddy.created_at.desc(), HikingBuddy.id.desc()).all()
    keyword_text = keyword.strip().lower()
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
            "created_at": to_beijing_time(buddy.created_at),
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
        status=BuddyStatus.RECRUITING,
    )
    db.add(buddy)
    db.commit()
    db.refresh(buddy)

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
                title="\u65b0\u7684\u642d\u5b50\u62db\u52df\u5f85\u5173\u6ce8",
                content=f"\u7528\u6237\u53d1\u5e03\u4e86\u642d\u5b50\u62db\u52df\u300a{buddy.custom_route or '\u5173\u8054\u8def\u7ebf'}\u300b\uff0c\u8bf7\u53ca\u65f6\u67e5\u770b\u3002",
            )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Create admin buddy review notification failed: %s", exc)

    try:
        _sync_buddy_to_es(buddy)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Sync buddy to ES failed: %s", exc)

    return success({"id": buddy.id}, "发布成功")


@router.get("/my/list")
def my_buddies(request: Request, db: Session = Depends(get_db)):
    """鎴戜笂鐨勫彂甯冨拰鐢宠"""
    my_posts = db.query(HikingBuddy).filter(
        HikingBuddy.publisher_id == request.state.user_id,
    ).order_by(HikingBuddy.created_at.desc()).all()

    my_applications = db.query(BuddyApplication).filter(
        BuddyApplication.applicant_id == request.state.user_id,
    ).order_by(BuddyApplication.created_at.desc()).all()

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
def get_buddy(buddy_id: int, db: Session = Depends(get_db)):
    """Get buddy detail with comments."""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "?????")

    comments = db.query(Comment).filter(
        Comment.target_type == CommentType.BUDDY,
        Comment.target_id == buddy_id,
    ).order_by(Comment.created_at.desc()).all()
    user_ids = [buddy.publisher_id] + [comment.user_id for comment in comments]
    users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(user_ids)).all()
    user_map = {
        user.id: {"username": user.username, "avatar": user.avatar}
        for user in users
    }
    publisher = user_map.get(buddy.publisher_id, {})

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
        "created_at": to_beijing_time(buddy.created_at),
        "comments": [
            {
                "id": comment.id,
                "user_id": comment.user_id,
                "username": user_map.get(comment.user_id, {}).get("username"),
                "avatar": user_map.get(comment.user_id, {}).get("avatar"),
                "content": comment.content,
                "created_at": to_beijing_time(comment.created_at),
            }
            for comment in comments
        ],
    })


@router.post("/{buddy_id}/like")
def like_buddy(buddy_id: int, request: Request, db: Session = Depends(get_db)):
    """Like a buddy recruitment and notify the publisher."""
    buddy = db.query(HikingBuddy).filter(HikingBuddy.id == buddy_id).first()
    if not buddy:
        return error(404, "?????")

    if not hasattr(buddy, "likes"):
        return error(400, "???????????????????????")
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

    return success({"likes": buddy.likes}, "????")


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
    }, "????")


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

    application = BuddyApplication(
        buddy_id=buddy_id,
        applicant_id=request.state.user_id,
        intro=body.intro,
        status=ApplicationStatus.PENDING,
    )
    db.add(application)
    db.commit()
    db.refresh(application)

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
        if buddy.recruit_count is not None and buddy.recruit_count > 0:
            buddy.recruit_count -= 1
            if buddy.recruit_count == 0:
                buddy.status = BuddyStatus.FULL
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
