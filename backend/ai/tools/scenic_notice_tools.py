"""山野智行 — 景区公告工具（第二阶段适配器）

高德 API 无法覆盖景区开放状态、封山通知、临时管制等信息，
此类信息优先级为：官方 API/RSS > 授权网页同步 > 人工维护兜底数据。

当前实现为"适配器 + 兜底数据"模式：
- OfficialNoticeAdapter: 预留的官方接口适配器（如景区官网 API/RSS），
  未配置数据源时自动跳过，接口签名保持稳定，未来接入无需改动工作流；
- 人工维护兜底数据: SCENIC_NOTICES 字典，由平台运营人工维护，
  每条公告必须带"数据时间"，模型提示词会强制要求引用该时间。

约束：
- 公告查询不发起任何外部请求（除非未来启用官方适配器），无超时风险；
- 兜底数据明确标注"人工维护"，模型会提示用户以景区官方最新公告为准。
"""
import logging
from datetime import datetime

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class NoticeArgs(BaseModel):
    scenic_area: str = Field(
        ...,
        min_length=1,
        max_length=40,
        description="景区名称关键词，如'武功山'、'四姑娘山'、'黄山'",
    )


# ─── 人工维护兜底数据（运营定期更新，必须带数据时间） ──────────

SCENIC_NOTICES: dict[str, dict] = {
    "武功山": {
        "data_time": "2026-08-01",
        "notices": [
            "金顶区域风力较大时（≥7级）索道可能临时停运，请出行前查看景区官方公告。",
            "夜间徒步登顶需在游客中心登记，未登记禁止夜爬。",
            "帐篷节等大型活动期间山顶营地实行预约制。",
        ],
        "official_channel": "武功山景区官方公众号 / 官网 wugongshan.com",
    },
    "四姑娘山": {
        "data_time": "2026-08-01",
        "notices": [
            "进入海子沟、长坪沟徒步需在户外活动管理中心备案，雇用持证向导。",
            "冬季（11月-次年4月）大雪封山期间部分区域禁止进入。",
            "海拔超过3500米区域注意高反，建议携带氧气瓶。",
        ],
        "official_channel": "四姑娘山景区管理局官方公告",
    },
    "黄山": {
        "data_time": "2026-08-01",
        "notices": [
            "雷雨天气西海大峡谷、天都峰等区域临时关闭。",
            "冬季12月-3月莲花峰、西海大峡谷轮流封闭维护。",
        ],
        "official_channel": "黄山风景区官方公告",
    },
}

_FALLBACK_NOTICE = (
    "景区公告库中暂无「{scenic_area}」的维护数据。"
    "请注意：景区开放状态、封山通知、临时管制等信息请以景区官方渠道"
    "（官网/官方公众号/文旅部门发布）为准，出行前务必再次核实。"
)


class OfficialNoticeAdapter:
    """官方公告数据源适配器（预留接口，未来接入官方 API/RSS）。

    子类/配置方只需实现 fetch(scenic_area) 并返回与
    SCENIC_NOTICES 相同结构的 dict；启用后自动优先于兜底数据。
    """

    enabled = False

    async def fetch(self, scenic_area: str) -> dict | None:  # pragma: no cover - 预留
        return None


_notice_adapter = OfficialNoticeAdapter()


async def _scenic_notice(scenic_area: str) -> str:
    # 1) 官方适配器（当前未启用）
    if _notice_adapter.enabled:
        try:
            official = await _notice_adapter.fetch(scenic_area)
            if official:
                return _format_notice(scenic_area, official, source="官方接口")
        except Exception as exc:  # noqa: BLE001 - 官方源失败降级到兜底数据
            logger.warning("景区公告官方适配器查询失败，降级兜底数据: %s", exc)

    # 2) 人工维护兜底数据
    for name, data in SCENIC_NOTICES.items():
        if name in scenic_area or scenic_area in name:
            return _format_notice(scenic_area, data, source="平台人工维护")

    return _FALLBACK_NOTICE.format(scenic_area=scenic_area)


def _format_notice(scenic_area: str, data: dict, source: str) -> str:
    lines = [f"【{scenic_area} 景区公告（来源：{source}，数据时间：{data['data_time']}）】"]
    lines.extend(f"- {item}" for item in data.get("notices", []))
    if data.get("official_channel"):
        lines.append(f"官方渠道：{data['official_channel']}")
    lines.append("提示：以上为整理时信息，出行前请以景区官方最新公告为准。")
    return "\n".join(lines)


scenic_notice_query = StructuredTool.from_function(
    coroutine=_scenic_notice,
    name="scenic_notice_query",
    description="查询景区公告信息：开放状态、封山通知、临时管制、预约要求等。数据来自平台维护（带数据时间），回答时必须提醒用户以景区官方最新公告为准。",
    args_schema=NoticeArgs,
)


def update_notices(scenic_area: str, notices: list[str], data_time: str, official_channel: str = "") -> None:
    """运营人工更新兜底公告数据（供管理后台/脚本调用）。"""
    SCENIC_NOTICES[scenic_area] = {
        "data_time": data_time or datetime.now().strftime("%Y-%m-%d"),
        "notices": notices,
        "official_channel": official_channel,
    }


SCENIC_NOTICE_TOOLS: list[StructuredTool] = [scenic_notice_query]

__all__ = ["SCENIC_NOTICE_TOOLS", "scenic_notice_query", "update_notices", "SCENIC_NOTICES"]
