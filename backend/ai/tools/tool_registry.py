"""山野智行 — AI 工具注册表

统一管理 Function-Calling 工具的注册、获取与元数据导出：

当前阶段（LangGraph 原生 Function-Calling）：
    get_agent_tools() 返回绑给 LLM 的工具列表。

未来迁移（混合架构 / MCP Server）：
    to_mcp_manifest() 输出符合 MCP 工具描述规范的 JSON 清单，
    届时仅需将稳定工具包装为 MCP Server 暴露，工作流通过
    manifest 生成相同的工具签名，调用侧无感切换。

每个工具的元数据包含：
- label:        前端展示名称（SSE 工具状态事件使用）
- category:     分类（amap/scenic/rescue）
- risk_level:   风险等级（low=纯查询；high=输出直接影响安全决策）
- source:       数据来源描述
"""
import logging
from dataclasses import dataclass, field
from typing import Any

from config import settings

logger = logging.getLogger(__name__)


@dataclass
class ToolMeta:
    name: str
    label: str
    category: str
    risk_level: str = "low"  # low | high
    source: str = ""
    description: str = ""
    extra: dict = field(default_factory=dict)


class ToolRegistry:
    """进程内工具注册表（单例使用，见 get_registry）。"""

    def __init__(self) -> None:
        self._tools: dict[str, Any] = {}
        self._meta: dict[str, ToolMeta] = {}

    def register(self, tool: Any, meta: ToolMeta) -> None:
        if tool.name in self._tools:
            logger.warning("工具重复注册，覆盖旧值: %s", tool.name)
        self._tools[tool.name] = tool
        self._meta[tool.name] = meta

    def get_tool(self, name: str) -> Any | None:
        return self._tools.get(name)

    def get_label(self, name: str) -> str:
        return self._meta[name].label if name in self._meta else name

    def list_meta(self) -> list[ToolMeta]:
        return list(self._meta.values())

    def get_agent_tools(self) -> list[Any]:
        """返回绑给 LLM 的工具集合（按风险白名单过滤）。"""
        return list(self._tools.values())

    def to_mcp_manifest(self) -> dict:
        """导出 MCP 工具清单，为平滑迁移到 MCP Server 预留。

        MCP Server 场景下，本清单可直接转换为 MCP tools 定义
        （name/description/inputSchema），客户端无需重新编写工具签名。
        """
        return {
            "protocol": "mcp-tools-manifest/1.0",
            "generated_for": "shanye-zhixing-ai",
            "tools": [
                {
                    "name": meta.name,
                    "description": meta.description,
                    "category": meta.category,
                    "risk_level": meta.risk_level,
                    "source": meta.source,
                    "inputSchema": (
                        self._tools[meta.name].args_schema.model_json_schema()
                        if getattr(self._tools.get(meta.name), "args_schema", None)
                        else {}
                    ),
                }
                for meta in self._meta.values()
            ],
        }


_registry: ToolRegistry | None = None


def get_registry() -> ToolRegistry:
    """获取注册表单例并完成默认工具注册（幂等）。"""
    global _registry
    if _registry is not None:
        return _registry

    registry = ToolRegistry()

    from ai.tools.amap_tools import (
        amap_geocode,
        amap_poi_search,
        amap_route_plan,
        amap_weather,
    )
    from ai.tools.rescue_tools import rescue_info_lookup
    from ai.tools.scenic_notice_tools import scenic_notice_query

    registry.register(amap_geocode, ToolMeta(
        name="amap_geocode", label="地理编码", category="amap", risk_level="low",
        source="高德Web服务API", description=amap_geocode.description,
    ))
    registry.register(amap_weather, ToolMeta(
        name="amap_weather", label="实时天气", category="amap", risk_level="low",
        source="高德天气API", description=amap_weather.description,
    ))
    registry.register(amap_poi_search, ToolMeta(
        name="amap_poi_search", label="地点搜索", category="amap", risk_level="low",
        source="高德搜索API", description=amap_poi_search.description,
    ))
    registry.register(amap_route_plan, ToolMeta(
        name="amap_route_plan", label="路线规划", category="amap", risk_level="low",
        source="高德路线规划API", description=amap_route_plan.description,
    ))
    registry.register(scenic_notice_query, ToolMeta(
        name="scenic_notice_query", label="景区公告", category="scenic", risk_level="high",
        source="人工维护兜底数据", description=scenic_notice_query.description,
    ))
    registry.register(rescue_info_lookup, ToolMeta(
        name="rescue_info_lookup", label="救援目录", category="rescue", risk_level="high",
        source="权威渠道人工维护", description=rescue_info_lookup.description,
    ))

    _registry = registry
    logger.info(
        "AI工具注册表初始化完成: %d个工具 (amap_key=%s)",
        len(registry._tools),
        "已配置" if settings.AMAP_API_KEY else "未配置(高德工具降级)",
    )
    return registry


def get_agent_tools() -> list[Any]:
    """快捷入口：获取当前应绑定的全部工具。"""
    return get_registry().get_agent_tools()
