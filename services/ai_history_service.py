from datetime import datetime

from sqlalchemy.orm import Session

from models.ai_chat import AIConversation, AIMessage, AIMessageRole
from utils.response import to_beijing_time

DEFAULT_CONVERSATION_TITLE = "新的对话"


def _make_title(query: str) -> str:
    compact = " ".join(query.strip().split())
    return (compact[:28] + "...") if len(compact) > 28 else compact or DEFAULT_CONVERSATION_TITLE


def serialize_conversation(conversation: AIConversation, last_message: str = "") -> dict:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "last_message": last_message,
        "dify_conversation_id": conversation.dify_conversation_id,
        "created_at": to_beijing_time(conversation.created_at) if conversation.created_at else None,
        "updated_at": to_beijing_time(conversation.updated_at) if conversation.updated_at else None,
    }


def serialize_message(message: AIMessage) -> dict:
    role = message.role.value if hasattr(message.role, "value") else message.role
    return {
        "id": message.id,
        "role": str(role).lower(),
        "content": message.content,
        "created_at": to_beijing_time(message.created_at) if message.created_at else None,
    }


def get_or_create_conversation(
    db: Session,
    user_id: int,
    query: str,
    conversation_id: int | None = None,
) -> AIConversation:
    if conversation_id is not None:
        conversation = (
            db.query(AIConversation)
            .filter(AIConversation.id == conversation_id, AIConversation.user_id == user_id)
            .first()
        )
        if conversation:
            return conversation

    conversation = AIConversation(user_id=user_id, title=_make_title(query))
    db.add(conversation)
    db.flush()
    return conversation


def create_conversation(
    db: Session,
    user_id: int,
    title: str = DEFAULT_CONVERSATION_TITLE,
) -> AIConversation:
    conversation = AIConversation(user_id=user_id, title=title)
    db.add(conversation)
    db.flush()
    return conversation


def add_message(
    db: Session,
    user_id: int,
    conversation_id: int,
    role: AIMessageRole,
    content: str,
) -> AIMessage:
    message = AIMessage(
        conversation_id=conversation_id,
        user_id=user_id,
        role=role,
        content=content,
    )
    db.add(message)
    return message


def update_conversation_after_message(
    db: Session,
    conversation: AIConversation,
    query: str | None = None,
    dify_conversation_id: str | None = None,
) -> None:
    if dify_conversation_id:
        conversation.dify_conversation_id = dify_conversation_id
    if query and conversation.title == DEFAULT_CONVERSATION_TITLE:
        conversation.title = _make_title(query)
    conversation.updated_at = datetime.utcnow()
    db.add(conversation)


def list_conversations(db: Session, user_id: int, limit: int = 30) -> list[dict]:
    conversations = (
        db.query(AIConversation)
        .filter(AIConversation.user_id == user_id)
        .order_by(AIConversation.updated_at.desc(), AIConversation.id.desc())
        .limit(limit)
        .all()
    )

    items = []
    for conversation in conversations:
        last = (
            db.query(AIMessage)
            .filter(AIMessage.conversation_id == conversation.id)
            .order_by(AIMessage.id.desc())
            .first()
        )
        items.append(serialize_conversation(conversation, last.content if last else ""))
    return items


def get_conversation_messages(db: Session, user_id: int, conversation_id: int) -> list[dict] | None:
    conversation = (
        db.query(AIConversation)
        .filter(AIConversation.id == conversation_id, AIConversation.user_id == user_id)
        .first()
    )
    if not conversation:
        return None

    messages = (
        db.query(AIMessage)
        .filter(AIMessage.conversation_id == conversation.id)
        .order_by(AIMessage.id.asc())
        .all()
    )
    return [serialize_message(message) for message in messages]


def delete_conversation(db: Session, user_id: int, conversation_id: int) -> bool:
    conversation = (
        db.query(AIConversation)
        .filter(AIConversation.id == conversation_id, AIConversation.user_id == user_id)
        .first()
    )
    if not conversation:
        return False

    db.query(AIMessage).filter(AIMessage.conversation_id == conversation.id).delete()
    db.delete(conversation)
    return True


def clear_user_history(db: Session, user_id: int) -> None:
    conversation_ids = [
        row.id for row in db.query(AIConversation.id).filter(AIConversation.user_id == user_id).all()
    ]
    if conversation_ids:
        db.query(AIMessage).filter(AIMessage.conversation_id.in_(conversation_ids)).delete(
            synchronize_session=False
        )
        db.query(AIConversation).filter(AIConversation.id.in_(conversation_ids)).delete(
            synchronize_session=False
        )
