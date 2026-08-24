"""山野智行 — LangGraph Function-Calling 旅行规划工作流

在原 RAG 工作流（retrieve → generate）基础上引入原生工具调用：

    START
      -> route     判断是否需要实时工具（关键词白名单预过滤）
      -> retrieve  静态 RAG 检索（知识库 + 平台业务数据）
      -> agent     LLM 绑定工具决策（是否调用天气/地图/公告/救援工具）
      -> tools     执行工具调用（超时/降级/审计在工具层保障）
      -> generate  合并检索资料与工具结果，流式生成最终回答
      -> END

与 langgraph_service.py 的关系：
    本模块是其升级版，事件协议完全兼容（conversation_id / content / done /
    error），路由层 ai.py 只需切换导入；langgraph_service 保留用于回切。

安全约束（防止模型无限制调用高风险工具）：
- route 节点先做关键词预过滤，非工具类问题不进入工具决策，省 token 且可控；
- 工具轮次上限 AI_TOOL_MAX_ROUNDS（默认2），防止死循环；
- 涉及救援/公告的高风险输出，提示词强制要求引用工具结果并提示以官方为准；
- 工具失败返回可读降级信息，不阻断对话。

SSE 事件协议（在原协议上扩展 tool 事件，前端按需消费）：
    {"conversation_id": <thread_id>}          首个事件
    {"tool": name, "label": ..., "status": "running"}  工具开始执行
    {"tool": name, "label": ..., "status": "done"}     工具执行完成
    {"content": <token>}                       LLM 逐 token 输出
    {"done": True}                             结束
    {"content": ..., "error": ...}             异常降级
"""
import asyncio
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

TOOL_SYSTEM_PROMPT = (
    "你是工具决策器：根据用户问题和对话历史，判断是否需要调用工具获取实时信息，"
    "只做工具调用决策，不要直接回答用户问题。"
    "当问题涉及实时天气、地点位置、路线导航、距离耗时、景区开放/封山/管制公告、"
    "救援急救信息时，调用对应工具；其余情况不调用任何工具。"
    "不确定时优先不调用。工具参数中的地名请使用简体中文全称。"
)

# 工具触发关键词白名单（route 节点预过滤，命中才进入工具决策）
_TOOL_TRIGGERS: tuple[str, ...] = (
    # 天气
    "天气", "气温", "温度", "下雨", "降雨", "下雪", "降雪", "预报", "风力", "台风", "湿度",
    # 位置/路线/POI
    "在哪", "哪里", "怎么走", "怎么去", "怎么到达", "导航", "路线规划", "驾车", "自驾",
    "公交", "骑行", "距离", "耗时", "多久", "几公里", "附近", "周边", "坐标", "经纬度",
    # 景区公告
    "公告", "开放", "封山", "管制", "关闭", "暂停", "预约", "限流", "门票",
    # 救援
    "救援", "急救", "遇险", "迷路", "失温", "受伤", "骨折", "求救", "报警", "110", "120",
)

_TOOL_RESULT_HEADER = "【实时工具结果】（以下由工具实时返回，含数据来源与时间，回答时必须如实引用）"


class PlannerState(TypedDict, total=False):
    """工作流状态。"""

    question: str
    need_tools: bool
    tool_rounds: int
    documents: Annotated[list[str], operator.add]
    messages: Annotated[list[Any], operator.add]
    answer: str


_checkpointer: Any = None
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


def _needs_tools(question: str) -> bool:
    """关键词白名单预过滤：只有可能需要实时数据的问题才进入工具决策。"""
    if not settings.AI_TOOLS_ENABLED:
        return False
    return any(trigger in question for trigger in _TOOL_TRIGGERS)


async def _route_node(state: PlannerState) -> dict:
    """路由节点：判断是否需要实时工具。"""
    need = _needs_tools(state["question"])
    logger.info("工作流路由: need_tools=%s question=%.60s", need, state["question"])
    return {"need_tools": need, "tool_rounds": 0}


async def _retrieve_node(state: PlannerState) -> dict:
    """检索节点：静态知识库 + 平台业务数据。

    retrieve 内含同步 IO（FAISS 加载/SQL 查询/可能的 embedding 调用），
    放到线程池执行，避免阻塞事件循环导致其他接口排队超时。
    """
    docs = await asyncio.to_thread(retrieve, state["question"])
    logger.info("RAG 检索召回 %d 个片段", len(docs))
    return {"documents": docs}


async def _agent_node(state: PlannerState) -> dict:
    """工具决策节点：LLM 绑定工具决定是否调用（不直接回答用户）。"""
    from langchain_core.messages import SystemMessage

    from ai.tools.tool_registry import get_agent_tools

    llm_with_tools = _get_llm().bind_tools(get_agent_tools())
    messages: list[Any] = [SystemMessage(content=TOOL_SYSTEM_PROMPT)]
    messages.extend(state.get("messages", []))
    response = await llm_with_tools.ainvoke(messages)
    tool_calls = getattr(response, "tool_calls", None)
    logger.info(
        "工具决策: %s",
        [c.get("name") for c in tool_calls] if tool_calls else "无需调用工具",
    )
    return {"messages": [response]}


async def _tools_node(state: PlannerState) -> dict:
    """工具执行节点：执行 LLM 的工具调用，失败降级为可读信息。"""
    from langchain_core.messages import ToolMessage

    from ai.tools.tool_registry import get_registry

    registry = get_registry()
    last_message = state["messages"][-1]
    results: list[Any] = []

    for call in last_message.tool_calls:
        name = call.get("name", "")
        tool = registry.get_tool(name)
        if tool is None:
            results.append(ToolMessage(
                content=f"工具 {name} 不存在，请勿再次调用。",
                tool_call_id=call.get("id", ""),
            ))
            continue
        try:
            output = str(await tool.ainvoke(call.get("args", {})))
            logger.info("工具执行成功: %s args=%s", name, call.get("args"))
        except Exception as exc:  # noqa: BLE001 - 工具失败降级，不阻断对话
            logger.warning("工具执行失败: %s -> %s", name, exc)
            output = f"工具 {name} 执行失败：{exc}。请在回答中说明该实时数据暂不可用，并建议用户通过官方渠道核实。"
        results.append(ToolMessage(content=output, tool_call_id=call.get("id", "")))

    return {
        "messages": results,
        "tool_rounds": state.get("tool_rounds", 0) + 1,
    }


async def _generate_node(state: PlannerState) -> dict:
    """生成节点：合并检索资料、工具结果与对话历史，生成最终回答。"""
    from langchain_core.messages import AIMessage, SystemMessage

    context = "\n\n---\n\n".join(state.get("documents", []))
    blocks: list[str] = []
    if context:
        blocks.append(f"【检索资料】\n{context}")
    else:
        blocks.append("【检索资料】未检索到相关内容，请结合常识作答。")

    # 工具结果已通过 ToolMessage 存在于对话历史中，这里仅做显式强调
    has_tool_results = any(
        getattr(msg, "type", "") == "tool" for msg in state.get("messages", [])
    )
    if has_tool_results:
        blocks.append(
            f"{_TOOL_RESULT_HEADER}\n"
            "上方对话历史中的 tool 消息即实时工具返回结果，回答时必须如实引用其数据来源与时间；"
            "天气/路线等实时结论需注明来自高德地图实时数据；公告与救援信息需提醒以官方最新发布为准。"
        )

    messages: list[Any] = [SystemMessage(content=f"{SYSTEM_PROMPT}\n\n" + "\n\n".join(blocks))]
    messages.extend(state.get("messages", []))

    response = await _get_llm().ainvoke(messages)
    return {
        "answer": response.content,
        "messages": [AIMessage(content=response.content)],
    }


def _after_retrieve(state: PlannerState) -> str:
    return "agent" if state.get("need_tools") else "generate"


def _after_agent(state: PlannerState) -> str:
    last_message = state["messages"][-1] if state.get("messages") else None
    has_calls = bool(getattr(last_message, "tool_calls", None))
    if has_calls and state.get("tool_rounds", 0) < settings.AI_TOOL_MAX_ROUNDS:
        return "tools"
    if has_calls:
        logger.warning("工具调用达到上限 %d 轮，强制进入生成节点", settings.AI_TOOL_MAX_ROUNDS)
    return "generate"


def _build_graph() -> Any:
    """构建并编译 Function-Calling 工作流。"""
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, START, StateGraph

    global _checkpointer
    _checkpointer = _checkpointer or MemorySaver()

    builder = StateGraph(PlannerState)
    builder.add_node("route", _route_node)
    builder.add_node("retrieve", _retrieve_node)
    builder.add_node("agent", _agent_node)
    builder.add_node("tools", _tools_node)
    builder.add_node("generate", _generate_node)

    builder.add_edge(START, "route")
    builder.add_edge("route", "retrieve")
    builder.add_conditional_edges(
        "retrieve",
        _after_retrieve,
        {"agent": "agent", "generate": "generate"},
    )
    builder.add_conditional_edges(
        "agent",
        _after_agent,
        {"tools": "tools", "generate": "generate"},
    )
    builder.add_edge("tools", "agent")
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
    """流式输出工作流对话事件（协议兼容 langgraph_service / dify_service）。

    扩展事件：工具开始/结束状态，前端用于展示"正在查询实时数据"等提示。
    """
    from ai.tools.tool_registry import get_registry

    try:
        registry = get_registry()
    except Exception as exc:  # noqa: BLE001 - 注册表初始化失败也不能炸掉SSE流
        logger.exception("AI工具注册表初始化失败: %s", exc)
        yield {
            "content": "AI 助手工具初始化失败，请在后端虚拟环境执行 pip install -r requirements.txt 后重启。",
            "error": str(exc),
            "done": True,
        }
        return

    thread_id = conversation_id or _new_thread_id(user_id)
    config = {"configurable": {"thread_id": thread_id}}
    yield {"conversation_id": thread_id}

    try:
        from langchain_core.messages import HumanMessage
    except ImportError as exc:
        yield {
            "content": "AI 助手依赖未安装，请在项目虚拟环境执行 pip install -r backend/requirements.txt。",
            "error": str(exc),
            "done": True,
        }
        return

    input_state: PlannerState = {
        "question": query,
        "messages": [HumanMessage(content=query)],
    }

    graph = _get_graph()
    try:
        async for event in graph.astream_events(input_state, config, version="v2"):
            event_type = event["event"]
            metadata = event.get("metadata") or {}
            node = metadata.get("langgraph_node", "")
            if event_type == "on_chat_model_stream":
                # 只透传 generate 节点的 token，避免 agent 决策阶段的
                # 前导文本（部分模型在工具调用前会输出短句）混入正文
                if node != "generate":
                    continue
                token = _extract_token(event["data"].get("chunk"))
                if token:
                    yield {"content": token}
            elif event_type == "on_tool_start":
                name = event.get("name", "")
                yield {"tool": name, "label": registry.get_label(name), "status": "running"}
            elif event_type == "on_tool_end":
                name = event.get("name", "")
                yield {"tool": name, "label": registry.get_label(name), "status": "done"}
    except Exception as exc:  # noqa: BLE001 - 对话异常降级为可读提示
        logger.exception("旅行规划工作流异常: %s", exc)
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
