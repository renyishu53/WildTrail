import json
from collections.abc import AsyncGenerator

import httpx

from config import settings


async def iter_chat_events(
    user_id: int,
    query: str,
    conversation_id: str | None = None,
) -> AsyncGenerator[dict, None]:
    """Stream Dify chat events as normalized dictionaries."""
    request_body = {
        "inputs": {},
        "query": query,
        "response_mode": "streaming",
        "user": str(user_id),
    }
    if conversation_id:
        request_body["conversation_id"] = conversation_id

    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        async with client.stream(
            "POST",
            f"{settings.DIFY_BASE_URL}/v1/chat-messages",
            json=request_body,
            headers={
                "Authorization": f"Bearer {settings.DIFY_API_KEY}",
                "Content-Type": "application/json",
            },
        ) as response:
            if response.status_code >= 400:
                error_text = await response.aread()
                yield {
                    "content": "AI 助手暂时无法响应，请检查 Dify 服务和应用 API Key。",
                    "error": error_text.decode("utf-8", errors="ignore"),
                    "done": True,
                }
                return

            async for line in response.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue

                payload_str = line[5:].strip()
                if payload_str == "[DONE]":
                    yield {"done": True}
                    continue

                try:
                    data = json.loads(payload_str)
                except (json.JSONDecodeError, AttributeError):
                    continue

                cid = data.get("conversation_id")
                if cid:
                    yield {"conversation_id": cid}

                answer = data.get("answer") or data.get("content")
                if answer:
                    yield {"content": answer}

                if data.get("event") in {"message_end", "workflow_finished"}:
                    yield {"done": True}


async def chat_stream(
    user_id: int,
    query: str,
    conversation_id: str | None = None,
) -> AsyncGenerator[str, None]:
    """Compatibility wrapper that returns SSE data lines."""
    async for event in iter_chat_events(user_id, query, conversation_id):
        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
