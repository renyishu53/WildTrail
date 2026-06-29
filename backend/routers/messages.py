from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import and_, desc, or_
from sqlalchemy.orm import Session

from models import get_db
from models.private_message import PrivateMessage
from models.user import User
from services.notification_service import create_private_message_notification
from utils.response import error, success, to_beijing_time

router = APIRouter(prefix="/api/messages", tags=["私信"])


class MessageBody(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def content_required(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("消息内容不能为空")
        if len(text) > 800:
            raise ValueError("消息内容不能超过800字")
        return text


def _user_payload(user: User | None) -> dict:
    if not user:
        return {}
    return {
        "user_id": user.id,
        "username": user.username,
        "avatar": user.avatar,
    }


@router.get("/conversations")
def list_conversations(request: Request, db: Session = Depends(get_db)):
    current_id = request.state.user_id
    rows = db.query(PrivateMessage).filter(
        or_(PrivateMessage.sender_id == current_id, PrivateMessage.receiver_id == current_id)
    ).order_by(desc(PrivateMessage.created_at), desc(PrivateMessage.id)).all()

    latest_by_user: dict[int, PrivateMessage] = {}
    for row in rows:
        other_id = row.receiver_id if row.sender_id == current_id else row.sender_id
        if other_id not in latest_by_user:
            latest_by_user[other_id] = row

    user_ids = list(latest_by_user.keys())
    users = db.query(User).filter(User.id.in_(user_ids)).all() if user_ids else []
    user_map = {user.id: user for user in users}

    items = []
    for other_id, row in latest_by_user.items():
        unread_count = db.query(PrivateMessage).filter(
            PrivateMessage.sender_id == other_id,
            PrivateMessage.receiver_id == current_id,
            PrivateMessage.is_read == False,
        ).count()
        items.append({
            **_user_payload(user_map.get(other_id)),
            "last_message": row.content,
            "last_time": to_beijing_time(row.created_at),
            "last_at": row.created_at.isoformat() if row.created_at else "",
            "unread_count": unread_count,
        })

    return success(items)


@router.get("/{user_id}")
def get_thread(user_id: int, request: Request, db: Session = Depends(get_db)):
    current_id = request.state.user_id
    if user_id == current_id:
        return error(400, "不能给自己发送私信")

    other = db.query(User).filter(User.id == user_id).first()
    if not other:
        return error(404, "用户不存在")

    rows = db.query(PrivateMessage).filter(
        or_(
            and_(PrivateMessage.sender_id == current_id, PrivateMessage.receiver_id == user_id),
            and_(PrivateMessage.sender_id == user_id, PrivateMessage.receiver_id == current_id),
        )
    ).order_by(PrivateMessage.created_at.asc(), PrivateMessage.id.asc()).all()

    db.query(PrivateMessage).filter(
        PrivateMessage.sender_id == user_id,
        PrivateMessage.receiver_id == current_id,
        PrivateMessage.is_read == False,
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()

    return success({
        "user": _user_payload(other),
        "messages": [
            {
                "id": row.id,
                "sender_id": row.sender_id,
                "receiver_id": row.receiver_id,
                "content": row.content,
                "is_read": row.is_read,
                "created_at": to_beijing_time(row.created_at),
            }
            for row in rows
        ],
    })


@router.post("/{user_id}")
def send_message(user_id: int, body: MessageBody, request: Request, db: Session = Depends(get_db)):
    current_id = request.state.user_id
    if user_id == current_id:
        return error(400, "不能给自己发送私信")

    receiver = db.query(User).filter(User.id == user_id).first()
    if not receiver:
        return error(404, "用户不存在")

    message = PrivateMessage(
        sender_id=current_id,
        receiver_id=user_id,
        content=body.content,
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    try:
        sender_name = db.query(User.username).filter(User.id == current_id).scalar() or "用户"
        create_private_message_notification(
            db=db,
            sender_id=current_id,
            receiver_id=user_id,
            sender_name=sender_name,
            content=body.content,
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Create private message notification failed: %s", exc)

    return success({
        "id": message.id,
        "sender_id": message.sender_id,
        "receiver_id": message.receiver_id,
        "content": message.content,
        "is_read": message.is_read,
        "created_at": to_beijing_time(message.created_at),
    }, "发送成功")
