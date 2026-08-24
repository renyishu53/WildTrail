"""山野智行 — LangGraph RAG 对话工作流

用 LangGraph 编排"检索知识库 → 生成回答"的 RAG 对话流程，
替代原 Dify 云平台的应用编排能力。

工作流:
    START → retrieve(向量检索) → generate(LLM 流式生成) → END

多轮记忆:
    通过 MemorySaver + thread_id 维护单进程内的对话状态，
    thread_id 复用 ai_conversations.dify_conversation_id 字段持久化，
    与原 Dify 版的会话映射机制保持向后兼容。

流式输出:
    通过 graph.astream_events(version="v2") 捕获 LLM 的 token 事件，
    标准化为 {content} / {conversation_id} / {done} 事件，保持与
    dify_service.iter_chat_events 相同的事件协议，路由层无需改动。
"""
import json
import logging
import operator
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated, Any, TypedDict

from config import settings
from services.rag_service import retrieve

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "你是「山野智行」平台的 AI 户外助手，面向徒步、登山、露营等户外出行用户。"
    "请优先基于下方带有来源和数据时间的资料作答，语气简洁、安全、可落地。"
    "静态知识库只代表整理时的通用信息；路线、商品、价格、库存等业务数据只能引用检索结果，不能自行补全或编造。"
    "如果没有提供实时数据，请明确说明无法确认，并引导用户到对应页面查看；不要把推测说成平台事实。"
    "遇到急救、迷路、失温等安全问题，优先建议联系当地官方救援，并提醒以景区、气象和救援部门最新公告为准。"
)


class AgentState(TypedDict, total=False):
    """工作流状态。"""

    question: str
    documents: Annotated[list[str], operator.add]
    messages: Annotated[list[Any], operator.add]
    answer: str


_checkpointer = None
_graph: Any = None
_llm_instance: Any = None


def _get_llm() -> Any:
    """构造并复用 OpenAI 兼容的对话模型（可接 OpenAI / DeepSeek / 智谱等）。"""
    global _llm_instance
    if _llm_instance is None:
        from langchain_openai import ChatOpenAI

        _llm_instance = ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL or None,
            temperature=settings.LLM_TEMPERATURE,
            streaming=True,
        )
    return _llm_instance


async def _retrieve_node(state: AgentState) -> dict:
    """检索节点：从向量知识库召回与问题相关的片段。"""
    docs = retrieve(state["question"])
    logger.info("RAG 检索召回 %d 个片段", len(docs))
    return {"documents": docs}


async def _generate_node(state: AgentState) -> dict:
    """生成节点：结合检索上下文与对话历史，调用 LLM 生成回答。"""
    context = "\n\n---\n\n".join(state.get("documents", []))
    context_block = (
        f"【检索资料】\n{context}"
        if context
        else "【检索资料】未检索到相关内容，请结合常识作答。"
    )

    from langchain_core.messages import AIMessage, SystemMessage

    messages: list[Any] = [SystemMessage(content=f"{SYSTEM_PROMPT}\n\n{context_block}")]
    messages.extend(state.get("messages", []))

    response = await _get_llm().ainvoke(messages)
    return {
        "answer": response.content,
        "messages": [AIMessage(content=response.content)],
    }


def _build_graph() -> Any:
    """构建并编译 RAG 工作流。"""
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, START, StateGraph

    global _checkpointer
    _checkpointer = _checkpointer or MemorySaver()
    builder = StateGraph(AgentState)
    builder.add_node("retrieve", _retrieve_node)
    builder.add_node("generate", _generate_node)
    builder.add_edge(START, "retrieve")
    builder.add_edge("retrieve", "generate")
    builder.add_edge("generate", END)
    return builder.compile(checkpointer=_checkpointer)


def _get_graph() -> Any:
    global _graph
    if _graph is None:
        _graph = _build_graph()
    return _graph


def _new_thread_id(user_id: int) -> str:
    return f"u{user_id}-{uuid.uuid4().hex[:16]}"


def _extract_token(chunk: Any) -> str:
    """从 LLM 流式 chunk 中提取纯文本 token。"""
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    # 部分 provider 的 chunk.content 可能是结构化列表
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, dict) and "text" in first:
            return str(first["text"])
    return ""


async def iter_chat_events(
    user_id: int,
    query: str,
    conversation_id: str | None = None,
) -> AsyncGenerator[dict, None]:
    """流式输出 LangGraph 对话事件。

    事件协议与 dify_service.iter_chat_events 一致，路由层无需改动：
        {"conversation_id": <thread_id>}  首个事件，供路由层持久化
        {"content": <token>}              LLM 逐 token 输出
        {"done": True}                    结束标记
        {"content": ..., "error": ...}    异常降级
    """
    thread_id = conversation_id or _new_thread_id(user_id)
    config = {"configurable": {"thread_id": thread_id}}
    yield {"conversation_id": thread_id}

    input_state: AgentState = {
        "question": query,
        "messages": [],
    }

    try:
        from langchain_core.messages import HumanMessage

        input_state["messages"] = [HumanMessage(content=query)]
    except ImportError as exc:
        yield {
            "content": "AI 助手依赖未安装，请在项目虚拟环境执行 pip install -r backend/requirements.txt。",
            "error": str(exc),
            "done": True,
        }
        return

    graph = _get_graph()
    try:
        async for event in graph.astream_events(input_state, config, version="v2"):
            if event["event"] != "on_chat_model_stream":
                continue
            token = _extract_token(event["data"].get("chunk"))
            if token:
                yield {"content": token}
    except Exception as exc:  # noqa: BLE001 - 对话异常降级为可读提示
        logger.exception("LangGraph 对话异常: %s", exc)
        yield {
            "content": "AI 助手暂时无法响应，请检查 LLM 服务配置（LLM_BASE_URL/LLM_API_KEY）。",
            "error": str(exc),
            "done": True,
        }
        return

    yield {"done": True}


async def chat_stream(
    user_id: int,
    query: str,
    conversation_id: str | None = None,
) -> AsyncGenerator[str, None]:
    """兼容封装：返回 SSE data 行。"""
    async for event in iter_chat_events(user_id, query, conversation_id):
        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
