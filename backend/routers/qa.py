"""
QA routes - search, publish, reply, like, and user list.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Request, Query
from pydantic import BaseModel, field_validator
from sqlalchemy import bindparam, func, text
from sqlalchemy.orm import Session

from models import get_db
from models.user import User, UserRole
from models.qa import QA, QAType, QACategory, QAStatus
from models.favorite import Favorite, FavoriteType
from utils.response import success, error, paginate, to_beijing_time
from services.es_service import sync_document, delete_document
from services.notification_service import (
    create_admin_post_review_notification,
    create_post_interaction_notification,
)

router = APIRouter(prefix="/api/qa", tags=["\u7ecf\u9a8c\u95ee\u7b54"])


class QACreateBody(BaseModel):
    type: str
    category: str
    title: str
    content: str

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value):
        mapping = {
            "\u7ecf\u9a8c": "experience",
            "\u7ecf\u9a8c\u5206\u4eab": "experience",
            "\u63d0\u95ee": "question",
            "\u95ee\u9898": "question",
        }
        normalized = mapping.get(str(value), str(value))
        if normalized not in {QAType.EXPERIENCE.value, QAType.QUESTION.value}:
            raise ValueError("type must be experience or question")
        return normalized

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value):
        mapping = {
            "\u8def\u7ebf\u653b\u7565": "risk",
            "\u88c5\u5907\u8bc4\u6d4b": "clothing",
            "\u5b89\u5168\u987b\u77e5": "emergency",
            "\u8425\u5730\u63a8\u8350": "beginner",
            "\u8def\u9910\u5206\u4eab": "maintenance",
            "\u5176\u4ed6": "team",
        }
        normalized = mapping.get(str(value), str(value))
        if normalized not in {item.value for item in QACategory}:
            raise ValueError("invalid category")
        return normalized


class QAReplyBody(BaseModel):
    content: str


class QAUpdateBody(BaseModel):
    type: str | None = None
    category: str | None = None
    title: str | None = None
    content: str | None = None

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, value):
        if value is None:
            return value
        return QACreateBody.normalize_type(value)

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value):
        if value is None:
            return value
        return QACreateBody.normalize_category(value)


def _qa_type_label(value: str | None) -> str:
    mapping = {
        "experience": "\u7ecf\u9a8c\u5206\u4eab",
        "question": "\u63d0\u95ee",
        "answer": "\u56de\u590d",
        "\u7ecf\u9a8c": "\u7ecf\u9a8c\u5206\u4eab",
        "\u7ecf\u9a8c\u5206\u4eab": "\u7ecf\u9a8c\u5206\u4eab",
        "\u63d0\u95ee": "\u63d0\u95ee",
        "\u95ee\u9898": "\u63d0\u95ee",
        "\u56de\u590d": "\u56de\u590d",
    }
    return mapping.get(value or "", value or "")


def _normalize_qa_type_filter(value: str) -> QAType | None:
    mapping = {
        "experience": QAType.EXPERIENCE,
        "EXPERIENCE": QAType.EXPERIENCE,
        "\u7ecf\u9a8c": QAType.EXPERIENCE,
        "\u7ecf\u9a8c\u5206\u4eab": QAType.EXPERIENCE,
        "question": QAType.QUESTION,
        "QUESTION": QAType.QUESTION,
        "\u63d0\u95ee": QAType.QUESTION,
        "\u63d0\u95ee\u6c42\u52a9": QAType.QUESTION,
        "\u95ee\u9898": QAType.QUESTION,
    }
    return mapping.get(value.strip())


def _normalize_qa_category_filter(value: str) -> QACategory | None:
    mapping = {
        item.value: item for item in QACategory
    }
    mapping.update({item.name: item for item in QACategory})
    mapping.update({
        "\u8def\u7ebf\u653b\u7565": QACategory.RISK,
        "\u88c5\u5907\u8bc4\u6d4b": QACategory.CLOTHING,
        "\u5b89\u5168\u987b\u77e5": QACategory.EMERGENCY,
        "\u8425\u5730\u63a8\u8350": QACategory.BEGINNER,
        "\u8def\u9910\u5206\u4eab": QACategory.MAINTENANCE,
        "\u5176\u4ed6": QACategory.TEAM,
    })
    return mapping.get(value.strip())


def _qa_category_label(value: str | None) -> str:
    mapping = {
        "risk": "\u8def\u7ebf\u653b\u7565",
        "clothing": "\u88c5\u5907\u8bc4\u6d4b",
        "emergency": "\u5b89\u5168\u987b\u77e5",
        "beginner": "\u8425\u5730\u63a8\u8350",
        "maintenance": "\u8def\u9910\u5206\u4eab",
        "team": "\u5176\u4ed6",
    }
    return mapping.get(value or "", value or "")


def _sync_qa_to_es(qa: QA) -> None:
    if qa.type == QAType.ANSWER:
        return

    doc = {
        "id": qa.id,
        "type": qa.type.value if hasattr(qa.type, 'value') else qa.type,
        "category": qa.category.value if hasattr(qa.category, 'value') else qa.category,
        "title": qa.title,
        "content": qa.content,
        "parent_id": qa.parent_id,
        "status": qa.status.value if hasattr(qa.status, 'value') else qa.status,
        "author_id": qa.author_id,
        "likes": qa.likes,
        "views": qa.views,
        "created_at": to_beijing_time(qa.created_at),
        "updated_at": to_beijing_time(qa.updated_at),
    }
    if qa.status == QAStatus.PUBLISHED:
        sync_document("qa", qa.id, doc)
    else:
        delete_document("qa", qa.id)


def _author_map(db: Session, author_ids: list[int]) -> dict[int, dict[str, str | None]]:
    if not author_ids:
        return {}
    users = db.query(User.id, User.username, User.avatar).filter(User.id.in_(author_ids)).all()
    return {user.id: {"username": user.username, "avatar": user.avatar} for user in users}


def _qa_item(qa: QA, authors: dict[int, dict[str, str | None]], replies_count: int = 0) -> dict:
    author = authors.get(qa.author_id, {})
    return {
        "id": qa.id,
        "type": qa.type.value if hasattr(qa.type, 'value') else qa.type,
        "type_label": _qa_type_label(qa.type.value if hasattr(qa.type, 'value') else qa.type),
        "category": qa.category.value if hasattr(qa.category, 'value') else qa.category,
        "category_label": _qa_category_label(qa.category.value if hasattr(qa.category, 'value') else qa.category),
        "title": qa.title,
        "excerpt": qa.content[:120],
        "content": qa.content,
        "author_id": qa.author_id,
        "username": author.get("username"),
        "avatar": author.get("avatar"),
        "status": qa.status.value if hasattr(qa.status, 'value') else qa.status,
        "likes_count": qa.likes or 0,
        "views": qa.views or 0,
        "replies_count": replies_count,
        "created_at": to_beijing_time(qa.created_at),
    }


@router.get("")
def search_qa(
    keyword: str = Query(default=""),
    type: str = Query(default=""),
    category: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = db.query(QA).filter(QA.parent_id.is_(None), QA.status == QAStatus.PUBLISHED)
    if type:
        type_filter = _normalize_qa_type_filter(type)
        if type_filter is None:
            return paginate([], 0, page, page_size)
        query = query.filter(QA.type == type_filter)
    if category:
        category_filter = _normalize_qa_category_filter(category)
        if category_filter is None:
            return paginate([], 0, page, page_size)
        query = query.filter(QA.category == category_filter)

    rows = query.order_by(QA.created_at.desc(), QA.id.desc()).all()
    keyword_text = keyword.strip().lower()
    filtered = []
    for qa in rows:
        haystack = f"{qa.title or ''} {qa.content or ''}".lower()
        if keyword_text and keyword_text not in haystack:
            continue
        filtered.append(qa)

    ids = [qa.id for qa in filtered]
    reply_counts: dict[int, int] = {}
    if ids:
        counts = db.query(QA.parent_id, func.count(QA.id)).filter(
            QA.parent_id.in_(ids),
            QA.type == QAType.ANSWER,
            QA.status == QAStatus.PUBLISHED,
        ).group_by(QA.parent_id).all()
        reply_counts = {parent_id: count for parent_id, count in counts}

    authors = _author_map(db, [qa.author_id for qa in filtered])
    items = [_qa_item(qa, authors, reply_counts.get(qa.id, 0)) for qa in filtered]
    total = len(items)
    start_idx = (page - 1) * page_size
    return paginate(items[start_idx:start_idx + page_size], total, page, page_size)


@router.post("")
@router.post("/")
def create_qa(body: QACreateBody, request: Request, db: Session = Depends(get_db)):
    # 管理员发布直接通过，无需审核
    user = db.query(User).filter(User.id == request.state.user_id).first()
    is_admin = user and user.role == UserRole.ADMIN

    qa = QA(
        type=body.type,
        category=body.category,
        title=body.title,
        content=body.content,
        author_id=request.state.user_id,
        status=QAStatus.PUBLISHED if is_admin else QAStatus.PENDING,
    )
    db.add(qa)
    db.commit()
    db.refresh(qa)

    # 同步ES
    if is_admin:
        try:
            _sync_qa_to_es(qa)
        except Exception:
            pass

    if not is_admin:
        try:
            admin_ids = [user.id for user in db.query(User.id).filter(User.role == UserRole.ADMIN).all()]
            if admin_ids:
                create_admin_post_review_notification(
                    db=db,
                    admin_user_ids=admin_ids,
                    post_type="qa",
                    post_id=qa.id,
                    title="新的问答内容待审核",
                    content=f"用户发布了问答内容《{qa.title}》，请及时审核。",
                )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create admin QA review notification failed: %s", exc)

    return success({"id": qa.id}, "发布成功，等待管理员审核" if not is_admin else "发布成功")


@router.get("/my/list")
def my_qa_list(request: Request, db: Session = Depends(get_db)):
    qas = db.query(QA).filter(
        QA.author_id == request.state.user_id,
        QA.parent_id.is_(None),
    ).order_by(QA.created_at.desc()).all()

    authors = _author_map(db, [q.author_id for q in qas])
    return success([
        {
            "id": q.id,
            "type": q.type.value if hasattr(q.type, 'value') else q.type,
            "type_label": _qa_type_label(q.type.value if hasattr(q.type, 'value') else q.type),
            "category": q.category.value if hasattr(q.category, 'value') else q.category,
            "category_label": _qa_category_label(q.category.value if hasattr(q.category, 'value') else q.category),
            "title": q.title,
            "content": q.content,
            "username": authors.get(q.author_id, {}).get("username"),
            "avatar": authors.get(q.author_id, {}).get("avatar"),
            "status": q.status.value if hasattr(q.status, 'value') else q.status,
            "likes": q.likes or 0,
            "views": q.views or 0,
            "created_at": to_beijing_time(q.created_at),
        }
        for q in qas
    ])


@router.get("/{qa_id}")
def get_qa(qa_id: int, request: Request, db: Session = Depends(get_db)):
    qa = db.query(QA).filter(QA.id == qa_id).first()
    if not qa:
        return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728")
    if qa.type == QAType.ANSWER and qa.parent_id:
        parent = db.query(QA).filter(QA.id == qa.parent_id).first()
        if not parent:
            return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728\u6216\u5df2\u88ab\u5220\u9664")
        qa = parent

    # 访问控制：只允许发布者查看非公开状态的问答
    user_id = getattr(request.state, "user_id", None)
    if qa.status not in (QAStatus.PUBLISHED,) and qa.author_id != user_id:
        return error(404, "内容不存在或尚未发布")
    thread_id = qa.id

    qa.views = (qa.views or 0) + 1
    db.commit()

    replies = db.query(QA).filter(
        QA.parent_id == thread_id,
        QA.type == QAType.ANSWER,
        QA.status == QAStatus.PUBLISHED,
    ).order_by(QA.created_at.asc()).all()

    authors = _author_map(db, [qa.author_id] + [r.author_id for r in replies])
    favorite_count = db.query(func.count(Favorite.id)).filter(
        Favorite.target_type == FavoriteType.QA,
        Favorite.target_id == thread_id,
    ).scalar() or 0
    user_id = getattr(request.state, "user_id", None)
    target_ids = {thread_id, *[r.id for r in replies]}
    liked_ids = set()
    if user_id:
        liked_rows = db.execute(
            text(
                "SELECT target_id FROM content_likes "
                "WHERE user_id = :user_id AND target_type = 'qa'"
            ),
            {"user_id": user_id},
        ).all()
        liked_ids = {int(row[0]) for row in liked_rows if int(row[0]) in target_ids}
    return success({
        "id": qa.id,
        "type": qa.type.value if hasattr(qa.type, 'value') else qa.type,
        "type_label": _qa_type_label(qa.type.value if hasattr(qa.type, 'value') else qa.type),
        "category": qa.category.value if hasattr(qa.category, 'value') else qa.category,
        "category_label": _qa_category_label(qa.category.value if hasattr(qa.category, 'value') else qa.category),
        "title": qa.title,
        "content": qa.content,
        "author_id": qa.author_id,
        "username": authors.get(qa.author_id, {}).get("username"),
        "avatar": authors.get(qa.author_id, {}).get("avatar"),
        "status": qa.status.value if hasattr(qa.status, 'value') else qa.status,
        "likes": qa.likes or 0,
        "likes_count": qa.likes or 0,
        "is_liked": qa.id in liked_ids,
        "favorites_count": favorite_count,
        "views": qa.views or 0,
        "created_at": to_beijing_time(qa.created_at),
        "replies": [
            {
                "id": r.id,
                "type": r.type.value if hasattr(r.type, 'value') else r.type,
                "type_label": _qa_type_label(r.type.value if hasattr(r.type, 'value') else r.type),
                "content": r.content,
                "author_id": r.author_id,
                "username": authors.get(r.author_id, {}).get("username"),
                "avatar": authors.get(r.author_id, {}).get("avatar"),
                "likes": r.likes or 0,
                "likes_count": r.likes or 0,
                "is_liked": r.id in liked_ids,
                "created_at": to_beijing_time(r.created_at),
            }
            for r in replies
        ],
    })


@router.put("/{qa_id}")
def update_qa(qa_id: int, body: QAUpdateBody, request: Request, db: Session = Depends(get_db)):
    qa = db.query(QA).filter(QA.id == qa_id, QA.parent_id.is_(None)).first()
    if not qa:
        return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728\u6216\u5df2\u88ab\u5220\u9664")
    if qa.author_id != request.state.user_id:
        return error(403, "\u65e0\u6743\u7f16\u8f91\u8be5\u5185\u5bb9")

    if body.type is not None:
        qa.type = body.type
    if body.category is not None:
        qa.category = body.category
    if body.title is not None:
        title = body.title.strip()
        if len(title) < 2 or len(title) > 100:
            return error(400, "\u6807\u9898\u957f\u5ea6\u9700\u4e3a 2-100 \u4e2a\u5b57\u7b26")
        qa.title = title
    if body.content is not None:
        content = body.content.strip()
        if len(content) < 10:
            return error(400, "\u5185\u5bb9\u81f3\u5c11 10 \u4e2a\u5b57\u7b26")
        qa.content = content

    qa.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(qa)

    try:
        _sync_qa_to_es(qa)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Sync QA update to ES failed: %s", exc)

    return success({"id": qa.id}, "\u5185\u5bb9\u5df2\u66f4\u65b0")


@router.delete("/{qa_id}")
def delete_qa(qa_id: int, request: Request, db: Session = Depends(get_db)):
    qa = db.query(QA).filter(QA.id == qa_id, QA.parent_id.is_(None)).first()
    if not qa:
        return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728\u6216\u5df2\u88ab\u5220\u9664")
    if qa.author_id != request.state.user_id:
        return error(403, "\u65e0\u6743\u5220\u9664\u8be5\u5185\u5bb9")

    reply_ids = [row.id for row in db.query(QA.id).filter(QA.parent_id == qa.id).all()]
    target_ids = [qa.id, *reply_ids]

    db.execute(
        text("DELETE FROM content_likes WHERE target_type = 'qa' AND target_id IN :target_ids")
        .bindparams(bindparam("target_ids", expanding=True)),
        {"target_ids": target_ids},
    )
    db.query(Favorite).filter(
        Favorite.target_type == FavoriteType.QA,
        Favorite.target_id.in_(target_ids),
    ).delete(synchronize_session=False)
    db.query(QA).filter(QA.parent_id == qa.id).delete(synchronize_session=False)
    db.delete(qa)
    db.commit()

    try:
        delete_document("qa", qa_id)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Delete QA from ES failed: %s", exc)

    return success({"id": qa_id}, "\u5185\u5bb9\u5df2\u5220\u9664")


@router.post("/{qa_id}/reply")
def reply_qa(qa_id: int, body: QAReplyBody, request: Request, db: Session = Depends(get_db)):
    parent = db.query(QA).filter(QA.id == qa_id).first()
    if not parent:
        return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728")

    root = parent
    if parent.type == QAType.ANSWER and parent.parent_id:
        root = db.query(QA).filter(QA.id == parent.parent_id).first() or parent

    reply = QA(
        type=QAType.ANSWER,
        category=root.category,
        title=f"Re: {root.title}",
        content=body.content,
        parent_id=root.id,
        author_id=request.state.user_id,
        status=QAStatus.PUBLISHED,
    )
    db.add(reply)
    db.commit()
    db.refresh(reply)

    if root.author_id and root.author_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=root.author_id,
                event="comment",
                target_type="qa",
                target_id=root.id,
                title="\u95ee\u7b54\u6536\u5230\u56de\u590d",
                content=f"\u60a8\u53d1\u5e03\u7684\u95ee\u7b54\u300a{root.title}\u300b\u6536\u5230\u4e86\u65b0\u56de\u590d\uff1a{body.content[:50]}",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create QA reply notification failed: %s", exc)

    return success({"id": reply.id}, "\u56de\u590d\u6210\u529f")


@router.post("/{qa_id}/like")
def like_qa(qa_id: int, request: Request, db: Session = Depends(get_db)):
    qa = db.query(QA).filter(QA.id == qa_id).first()
    if not qa:
        return error(404, "\u5185\u5bb9\u4e0d\u5b58\u5728")

    like_params = {"user_id": request.state.user_id, "target_id": qa_id}
    existing = db.execute(
        text(
            "SELECT id FROM content_likes "
            "WHERE user_id = :user_id AND target_type = 'qa' AND target_id = :target_id "
            "LIMIT 1"
        ),
        like_params,
    ).first()

    if existing:
        db.execute(
            text(
                "DELETE FROM content_likes "
                "WHERE user_id = :user_id AND target_type = 'qa' AND target_id = :target_id"
            ),
            like_params,
        )
        qa.likes = max(0, (qa.likes or 0) - 1)
        db.commit()
        return success({"likes": qa.likes or 0, "is_liked": False}, "\u5df2\u53d6\u6d88\u70b9\u8d5e")

    db.execute(
        text(
            "INSERT INTO content_likes (user_id, target_type, target_id) "
            "VALUES (:user_id, 'qa', :target_id)"
        ),
        like_params,
    )

    qa.likes = (qa.likes or 0) + 1
    db.commit()

    if qa.author_id and qa.author_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=qa.author_id,
                event="like",
                target_type="qa",
                target_id=qa.id,
                title="\u95ee\u7b54\u6536\u5230\u70b9\u8d5e",
                content=f"\u60a8\u53d1\u5e03\u7684\u95ee\u7b54\u300a{qa.title}\u300b\u6536\u5230\u4e86\u65b0\u7684\u70b9\u8d5e\u3002",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create QA like notification failed: %s", exc)

    return success({"likes": qa.likes, "is_liked": True}, "\u70b9\u8d5e\u6210\u529f")

