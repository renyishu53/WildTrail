import json
import logging
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from models import SessionLocal, get_db
from models.ai_chat import AIMessageRole
from services.ai_history_service import (
    add_message,
    clear_user_history,
    create_conversation,
    delete_conversation,
    get_conversation_messages,
    get_or_create_conversation,
    list_conversations,
    serialize_conversation,
    update_conversation_after_message,
)
from services.travel_planner import iter_chat_events  # noqa: F401  # Function-Calling 工作流（langgraph_service/dify_service 保留以便回切）
from utils.response import error, success

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ai", tags=["AI助手"])


class ChatBody(BaseModel):
    query: str
    conversation_id: int | None = None


class ConversationCreateBody(BaseModel):
    title: str | None = None


async def _sse_generator(
    user_id: int,
    query: str,
    conversation_id: int | None = None,
) -> AsyncGenerator[str, None]:
    db = SessionLocal()
    try:
        async for line in _persisted_chat_lines(db, user_id, query, conversation_id):
            yield line
    finally:
        db.close()


async def _persisted_chat_lines(
    db: Session,
    user_id: int,
    query: str,
    conversation_id: int | None = None,
) -> AsyncGenerator[str, None]:
    conversation = get_or_create_conversation(db, user_id, query, conversation_id)
    add_message(db, user_id, conversation.id, AIMessageRole.USER, query)
    update_conversation_after_message(db, conversation, query=query)
    db.commit()
    db.refresh(conversation)

    payload = {"conversation": serialize_conversation(conversation)}
    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    assistant_content: list[str] = []
    dify_conversation_id = conversation.dify_conversation_id

    try:
        async for event in iter_chat_events(user_id, query, dify_conversation_id):
            if event.get("conversation_id"):
                dify_conversation_id = event["conversation_id"]

            if event.get("content"):
                assistant_content.append(event["content"])

            if event.get("done"):
                continue

            outbound = {key: value for key, value in event.items() if key != "done"}
            if outbound:
                yield f"data: {json.dumps(outbound, ensure_ascii=False)}\n\n"
    except Exception as exc:  # noqa: BLE001 - 最外层兜底，保证SSE永远正常结束
        logger.exception("AI 对话流异常: %s", exc)
        fallback = "AI 助手出现内部错误，请稍后重试，详细原因见后端日志。"
        assistant_content.append(fallback)
        yield f"data: {json.dumps({'content': fallback, 'error': str(exc)}, ensure_ascii=False)}\n\n"

    answer = "".join(assistant_content).strip()
    if answer:
        add_message(db, user_id, conversation.id, AIMessageRole.ASSISTANT, answer)
    update_conversation_after_message(
        db,
        conversation,
        query=query,
        dify_conversation_id=dify_conversation_id,
    )
    db.commit()

    yield f"data: {json.dumps({'done': True}, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat_post(body: ChatBody, request: Request):
    """POST SSE chat endpoint."""
    return StreamingResponse(
        _sse_generator(request.state.user_id, body.query, body.conversation_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chat")
async def chat_get(
    request: Request,
    query: str = Query(..., description="对话内容"),
    conversation_id: int | None = Query(default=None, description="历史会话ID"),
):
    """GET SSE chat endpoint for EventSource."""
    return StreamingResponse(
        _sse_generator(request.state.user_id, query, conversation_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history")
def get_history(request: Request, db: Session = Depends(get_db)):
    """List saved AI conversations for the current user."""
    logger.info("AI history list requested user_id=%s", request.state.user_id)
    return success(list_conversations(db, request.state.user_id))


@router.post("/history")
def create_history(
    request: Request,
    body: ConversationCreateBody | None = None,
    db: Session = Depends(get_db),
):
    """Create an empty AI conversation so it appears in history immediately."""
    logger.info("AI history create requested user_id=%s", request.state.user_id)
    title = ((body.title if body else None) or "新的对话").strip() or "新的对话"
    conversation = create_conversation(db, request.state.user_id, title)
    db.commit()
    db.refresh(conversation)
    return success(serialize_conversation(conversation))


@router.get("/history/{conversation_id}")
def get_history_detail(
    conversation_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """Get messages for a saved AI conversation."""
    logger.info(
        "AI history detail requested user_id=%s conversation_id=%s",
        request.state.user_id,
        conversation_id,
    )
    messages = get_conversation_messages(db, request.state.user_id, conversation_id)
    if messages is None:
        return error(404, "对话不存在或无权访问")
    return success(messages)


@router.delete("/history/{conversation_id}")
def delete_history_detail(
    conversation_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """Delete one saved AI conversation."""
    if not delete_conversation(db, request.state.user_id, conversation_id):
        return error(404, "对话不存在或无权访问")
    db.commit()
    return success(msg="对话已删除")


@router.delete("/history")
def delete_history(request: Request, db: Session = Depends(get_db)):
    """Clear all saved AI conversations for the current user."""
    clear_user_history(db, request.state.user_id)
    db.commit()
    return success(msg="对话历史已清除")
