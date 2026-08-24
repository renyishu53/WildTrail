"""山野智行 — 户外救援目录工具（第二阶段适配器）

为安全问题（迷路、失温、受伤、被困）提供权威救援信息：
- 全国通用应急电话（110/119/120/122/12379 预警中心）；
- 户外专项救援渠道（中国登山协会户外救援等）；
- 按区域维护的救援信息适配位（官方 API 接入预留）。

安全设计约束：
- 救援信息属于高风险工具输出，内容只引用权威渠道，不编造电话号码；
- 工具输出固定附带"保持体力/原地等待救援/报准确坐标"等应急指引；
- 模型提示词规定：涉及人身安全时必须优先输出救援电话，再给建议。
"""
import logging

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class RescueArgs(BaseModel):
    region: str | None = Field(
        None,
        max_length=30,
        description="区域名称（如'江西萍乡'、'四川阿坝'），可省略",
    )


# ─── 人工维护救援目录（权威通用渠道 + 区域信息） ──────────────

GENERAL_RESCUE = {
    "报警": "110",
    "火警/山火": "119",
    "急救": "120",
    "交通事故": "122",
    "国家突发事件预警信息中心": "12379",
    "中国登山协会户外救援（全国）": "可通过110转接或当地蓝天救援队",
}

REGION_RESCUE: dict[str, dict] = {
    "武功山": {
        "data_time": "2026-08-01",
        "rescue": "武功山景区救援电话：0799-7611999（景区应急救援）；萍乡市蓝天救援队可经110联动调度。",
        "notes": "金顶至发云殿一线手机信号弱，建议携带卫星通讯设备或提前下载离线地图。",
    },
    "四姑娘山": {
        "data_time": "2026-08-01",
        "rescue": "四姑娘山户外活动管理中心：0837-2791999；高海拔救援需联系持证向导并报备管理中心。",
        "notes": "山区昼夜温差大，失温风险高，冲锋衣/保温毯为必备装备。",
    },
}

_EMERGENCY_TIPS = (
    "应急通用指引：1) 保持体力与体温，失温时换干衣物、补充热量；"
    "2) 原地等待救援比盲目下撤更安全；"
    "3) 报警时提供：准确坐标（经纬度/最近地标）、人数、伤情、剩余物资；"
    "4) 手机电量优先用于求救与照明。"
)


async def _rescue_info(region: str | None = None) -> str:
    lines = ["【户外救援信息（权威渠道）】"]
    for name, phone in GENERAL_RESCUE.items():
        lines.append(f"- {name}: {phone}")

    if region:
        for name, data in REGION_RESCUE.items():
            if name in region or region in name:
                lines.append(f"\n【{region} 区域救援（数据时间：{data['data_time']}）】")
                lines.append(f"- {data['rescue']}")
                if data.get("notes"):
                    lines.append(f"- 风险提示: {data['notes']}")
                break

    lines.append(f"\n{_EMERGENCY_TIPS}")
    lines.append("提示：电话号码可能调整，紧急情况请优先拨打110/120。")
    return "\n".join(lines)


rescue_info_lookup = StructuredTool.from_function(
    coroutine=_rescue_info,
    name="rescue_info_lookup",
    description="查询户外遇险救援电话与应急指引（110/120等权威渠道及部分景区区域救援信息）。涉及迷路、失温、受伤等安全问题时必须调用本工具。",
    args_schema=RescueArgs,
)


RESCUE_TOOLS: list[StructuredTool] = [rescue_info_lookup]

__all__ = ["RESCUE_TOOLS", "rescue_info_lookup", "REGION_RESCUE", "GENERAL_RESCUE"]
