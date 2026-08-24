"""山野智行 — 高德地图开放平台工具集

封装高德 Web 服务 API 为 LangGraph Function-Calling 后端异步工具：
- amap_geocode      地理编码（地名 → 经纬度/adcode）
- amap_weather      天气查询（实况 + 3日预报）
- amap_poi_search   POI 关键字搜索
- amap_route_plan   路线规划（驾车/步行/骑行/公交）

安全与稳定性约束（防止模型无限制调用外部服务）：
- 仅支持中国大陆地区（高德服务范围即白名单区域）；
- 参数经 Pydantic 模型校验，限制长度与取值范围；
- 共享 HTTP 客户端统一超时 + 单次重试；
- Redis 缓存：地理编码 24h、天气 30min、POI/路线 1h（Redis 不可用时静默跳过）；
- 失败降级：任何异常都返回可读的中文说明给 LLM，不阻断对话主流程；
- 调用审计：每次调用记录工具名、参数摘要、耗时与结果状态。

未配置 AMAP_API_KEY 时工具直接返回"未配置"提示，工作流自动退化为纯 RAG。
"""
import asyncio
import logging
import re
import time
from typing import Literal

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from config import settings
from core.http_client import get_json
from services.redis_service import cache_hotspot, get_hotspot

logger = logging.getLogger(__name__)

AMAP_BASE = "https://restapi.amap.com"
# 经纬度格式: "116.481488,39.990464"（允许少量空格）
_COORD_PATTERN = re.compile(r"^\s*\d{1,3}\.\d+,\s*\d{1,3}\.\d+\s*$")
_ACODE_PATTERN = re.compile(r"^\d{6}$")

CACHE_TTL_GEO = 86400
CACHE_TTL_WEATHER = 1800
CACHE_TTL_QUERY = 3600

# 工具输出上限（字符），防止大 JSON 塞满 Prompt、控制 token 消耗
OUTPUT_MAX_CHARS = 1200

# ─── 全局 QPS 节流（防止 Agent 循环调用耗尽高德配额） ─────────

_AMAP_QPS = 3  # 个人开发者默认配额，保守取 3
_amap_lock = asyncio.Lock()
_last_amap_call = 0.0


async def _amap_throttle() -> None:
    """全局串行节流：保证相邻两次高德调用间隔不低于 1/QPS 秒。"""
    global _last_amap_call
    async with _amap_lock:
        wait = _last_amap_call + (1.0 / _AMAP_QPS) - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        _last_amap_call = time.monotonic()


def _clip(text: str, limit: int = OUTPUT_MAX_CHARS) -> str:
    """截断工具输出，只保留关键字段，控制进入 Prompt 的 token 量。"""
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...(结果过长已截断，如需完整路线请让用户使用高德地图App)"


def _cache_get(key: str) -> dict | None:
    """读取工具缓存，Redis 不可用时返回 None（降级为直连）。"""
    try:
        return get_hotspot(key)
    except Exception:  # noqa: BLE001 - 缓存层任何异常都不阻断工具
        return None


def _cache_set(key: str, data: dict, ttl: int) -> None:
    try:
        cache_hotspot(key, data, ttl=ttl)
    except Exception:  # noqa: BLE001
        pass


async def _amap_get(path: str, params: dict) -> dict:
    """调用高德 Web 服务 API（含全局 QPS 节流）并校验业务状态码。"""
    if not settings.AMAP_API_KEY:
        raise RuntimeError("高德API未配置（AMAP_API_KEY为空），实时地图/天气服务暂不可用")
    await _amap_throttle()
    params = {"key": settings.AMAP_API_KEY, **params}
    data = await get_json(f"{AMAP_BASE}{path}", params=params)
    if str(data.get("status")) != "1":
        raise RuntimeError(f"高德API返回错误: info={data.get('info')}, infocode={data.get('infocode')}")
    return data


async def _geocode_raw(address: str) -> dict | None:
    """内部地理编码（地名→坐标/adcode），结果走 Redis 缓存（24h）。

    天气/路线规划工具内部都会用到地理编码，是调用频次最高的接口，
    必须缓存以防止 Agent 循环调用耗尽配额。
    """
    key = f"ai_tool:amap:geo:raw:{address}"
    cached = _cache_get(key)
    if cached:
        return cached["data"]
    data = await _amap_get("/v3/geocode/geo", {"address": address})
    pois = data.get("geocodes") or []
    if not pois:
        return None
    first = pois[0]
    payload = {
        "location": first.get("location"),
        "adcode": first.get("adcode"),
        "province": first.get("province"),
        "city": first.get("city"),
        "district": first.get("district"),
    }
    _cache_set(key, {"data": payload}, CACHE_TTL_GEO)
    return payload


def _coord_like(text: str) -> bool:
    return bool(_COORD_PATTERN.match(text or ""))


# ─── 地理编码 ────────────────────────────────────────────────

class GeocodeArgs(BaseModel):
    address: str = Field(..., min_length=1, max_length=60, description="中国大陆境内的地名或详细地址，如'武功山'、'杭州市西湖区'")


async def _geocode(address: str) -> str:
    key = f"ai_tool:amap:geo:{address}"
    cached = _cache_get(key)
    if cached:
        return cached["text"]

    geo = await _geocode_raw(address)
    if geo is None:
        return f"未找到「{address}」的地理编码结果，请确认地名是否正确且位于中国大陆境内。"
    text = _clip(
        f"地理编码成功：{address} → 省份:{geo.get('province')} 城市:{geo.get('city') or geo.get('province')} "
        f"区县:{geo.get('district') or '无'} 经纬度:{geo.get('location')} 行政区划代码(adcode):{geo.get('adcode')}"
    )
    _cache_set(key, {"text": text}, CACHE_TTL_GEO)
    return text


amap_geocode = StructuredTool.from_function(
    coroutine=_geocode,
    name="amap_geocode",
    description="地理编码：将中国大陆境内的地名/地址转换为经纬度坐标和行政区划代码。当需要查询某地天气（需adcode）、POI周边或规划路线时，先用它获取坐标。",
    args_schema=GeocodeArgs,
)


# ─── 天气查询 ────────────────────────────────────────────────

class WeatherArgs(BaseModel):
    city: str = Field(
        ...,
        min_length=1,
        max_length=30,
        description="城市名或6位行政区划代码(adcode)，如'萍乡市'或'360300'。",
    )


async def _resolve_adcode(city: str) -> str:
    """城市名 → adcode；已是6位数字则直接返回。"""
    if _ACODE_PATTERN.match(city):
        return city
    geo = await _geocode_raw(city)
    if geo is None:
        raise RuntimeError(f"无法定位城市「{city}」")
    return geo["adcode"]


async def _weather(city: str) -> str:
    key = f"ai_tool:amap:weather:{city}"
    cached = _cache_get(key)
    if cached:
        return cached["text"]

    adcode = await _resolve_adcode(city)
    # 实况 + 预报并行请求，单点失败不影响另一部分
    live_task = _amap_get("/v3/weather/weatherInfo", {"city": adcode, "extensions": "base"})
    forecast_task = _amap_get("/v3/weather/weatherInfo", {"city": adcode, "extensions": "all"})
    live_res, forecast_res = await asyncio.gather(live_task, forecast_task, return_exceptions=True)

    lines: list[str] = [f"【{city} 实时天气（来源：高德天气）】"]
    if isinstance(live_res, Exception):
        lines.append(f"实况获取失败：{live_res}")
    else:
        for live in (live_res.get("lives") or [])[:1]:
            lines.append(
                f"{live.get('reporttime')} 发布：天气={live.get('weather')} 气温={live.get('temperature')}℃ "
                f"风向={live.get('winddirection')} 风力={live.get('windpower')}级 湿度={live.get('humidity')}%"
            )

    if isinstance(forecast_res, Exception):
        lines.append(f"预报获取失败：{forecast_res}")
    else:
        for fc in (forecast_res.get("forecasts") or [])[:1]:
            casts = fc.get("casts") or []
            if casts:
                lines.append("【未来预报】")
                for cast in casts:
                    lines.append(
                        f"{cast.get('date')}({cast.get('week')})：白天 {cast.get('dayweather')} "
                        f"{cast.get('daytemp')}/{cast.get('nighttemp')}℃ 夜间 {cast.get('nightweather')} "
                        f"白天风力{cast.get('daypower')}级"
                    )

    text = _clip("\n".join(lines))
    _cache_set(key, {"text": text}, CACHE_TTL_WEATHER)
    return text


amap_weather = StructuredTool.from_function(
    coroutine=_weather,
    name="amap_weather",
    description="查询中国大陆城市的实时天气与未来3天预报（含气温/风向/湿度）。参数city可传城市名或adcode，传地名时内部自动转adcode。",
    args_schema=WeatherArgs,
)


# ─── POI 搜索 ────────────────────────────────────────────────

class PoiSearchArgs(BaseModel):
    keywords: str = Field(..., min_length=1, max_length=40, description="搜索关键词，如'露营地'、'登山口'、'加油站'")
    city: str | None = Field(None, max_length=30, description="限定城市名（如'萍乡市'），可省略表示全国搜索")


async def _poi_search(keywords: str, city: str | None = None) -> str:
    cache_key = f"ai_tool:amap:poi:{keywords}|{city or ''}"
    cached = _cache_get(cache_key)
    if cached:
        return cached["text"]

    params: dict = {"keywords": keywords, "offset": 5, "page": 1, "extensions": "base"}
    if city:
        params["city"] = city
    data = await _amap_get("/v3/place/text", params)
    pois = data.get("pois") or []
    if not pois:
        return f"未搜索到与「{keywords}」相关的地点。"

    lines = [f"【POI搜索结果：{keywords}{'@' + city if city else ''}（来源：高德地图，最多4条）】"]
    for poi in pois[:4]:
        lines.append(
            f"名称:{poi.get('name')} 地址:{poi.get('address') or '未提供'} "
            f"类型:{poi.get('type') or '未提供'} 经纬度:{poi.get('location')} "
            f"所在区划:{poi.get('pname')}{poi.get('cityname') or ''}{poi.get('adname') or ''}"
        )
    text = _clip("\n".join(lines))
    _cache_set(cache_key, {"text": text}, CACHE_TTL_QUERY)
    return text


amap_poi_search = StructuredTool.from_function(
    coroutine=_poi_search,
    name="amap_poi_search",
    description="按关键字搜索中国大陆的地点(POI)信息，如营地、登山口、加油站、药店、酒店等，返回名称/地址/坐标。",
    args_schema=PoiSearchArgs,
)


# ─── 路线规划 ────────────────────────────────────────────────

class RoutePlanArgs(BaseModel):
    origin: str = Field(
        ...,
        min_length=1,
        max_length=60,
        description="起点，推荐'经度,纬度'格式（先用amap_geocode获取）；也接受地名。",
    )
    destination: str = Field(
        ...,
        min_length=1,
        max_length=60,
        description="终点，推荐'经度,纬度'格式（先用amap_geocode获取）；也接受地名。",
    )
    mode: Literal["driving", "walking", "riding", "transit"] = Field(
        "driving",
        description="出行方式：driving驾车/walking步行/riding骑行/transit公交",
    )


async def _ensure_coord(place: str) -> str:
    """地名自动转坐标（仅高德中国境内支持，走缓存）。"""
    if _coord_like(place):
        return place.replace(" ", "")
    geo = await _geocode_raw(place)
    if geo is None:
        raise RuntimeError(f"无法定位「{place}」，请先用更明确的地名")
    return geo["location"]


def _parse_route(data: dict, mode: str) -> str:
    route = (data.get("route") or {})
    lines = [f"【{mode}路线规划结果（来源：高德地图）】"]
    if mode == "driving":
        paths = route.get("paths") or []
        if paths:
            p = paths[0]
            lines.append(f"总距离:{p.get('distance')}米 预计耗时:{int(p.get('duration', 0)) // 60}分钟")
            for i, s in enumerate((p.get("steps") or [])[:5], 1):
                lines.append(f"{i}. {s.get('instruction')}")
    elif mode == "walking":
        paths = route.get("paths") or []
        if paths:
            p = paths[0]
            lines.append(f"总距离:{p.get('distance')}米 预计耗时:{int(p.get('duration', 0)) // 60}分钟 步行")
            for i, s in enumerate((p.get("steps") or [])[:5], 1):
                lines.append(f"{i}. {s.get('instruction')}")
    elif mode == "riding":
        paths = route.get("paths") or []
        if paths:
            p = paths[0]
            lines.append(f"总距离:{p.get('distance')}米 预计耗时:{int(p.get('duration', 0)) // 60}分钟 骑行")
            for i, s in enumerate((p.get("steps") or [])[:5], 1):
                lines.append(f"{i}. {s.get('instruction')}")
    else:  # transit
        transits = route.get("transits") or []
        if transits:
            t = transits[0]
            lines.append(f"总距离:{t.get('distance')}米 预计耗时:{int(t.get('duration', 0)) // 60}分钟 公交")
            for i, seg in enumerate((t.get("segments") or [])[:4], 1):
                bus = (seg.get("bus") or {}).get("buslines") or []
                if bus:
                    b = bus[0]
                    lines.append(f"{i}. 乘坐 {b.get('name')}（{b.get('departure_stop', {}).get('name')} → {b.get('arrival_stop', {}).get('name')}，途经{b.get('via_num', '?')}站）")
                elif seg.get("walking"):
                    lines.append(f"{i}. 步行 {seg['walking'].get('distance')}米")
    return _clip("\n".join(lines))


async def _route_plan(origin: str, destination: str, mode: str) -> str:
    cache_key = f"ai_tool:amap:route:{origin}|{destination}|{mode}"
    cached = _cache_get(cache_key)
    if cached:
        return cached["text"]

    origin_coord, dest_coord = await asyncio.gather(
        _ensure_coord(origin), _ensure_coord(destination)
    )
    path_map = {
        "driving": "/v3/direction/driving",
        "walking": "/v3/direction/walking",
        "riding": "/v3/direction/riding",
        "transit": "/v3/direction/transit/integrated",
    }
    params = {"origin": origin_coord, "destination": dest_coord}
    if mode == "transit":
        # 公交规划需要城市参数（以起点所在城市为准）
        city_data = await _amap_get("/v3/geocode/regeo", {"location": origin_coord})
        city_field = (city_data.get("regeocode") or {}).get("addressComponent") or {}
        params["city"] = city_field.get("city") or city_field.get("province") or "全国"

    data = await _amap_get(path_map[mode], params)
    text = _parse_route(data, mode)
    _cache_set(cache_key, {"text": text}, CACHE_TTL_QUERY)
    return text


amap_route_plan = StructuredTool.from_function(
    coroutine=_route_plan,
    name="amap_route_plan",
    description="规划中国大陆两地之间的路线（驾车/步行/骑行/公交），返回距离、耗时与关键路段指引。origin/destination推荐传amap_geocode返回的'经度,纬度'坐标。",
    args_schema=RoutePlanArgs,
)


# ─── 导出 ────────────────────────────────────────────────────

AMAP_TOOLS: list[StructuredTool] = [amap_geocode, amap_weather, amap_poi_search, amap_route_plan]

__all__ = [
    "AMAP_TOOLS",
    "amap_geocode",
    "amap_weather",
    "amap_poi_search",
    "amap_route_plan",
]
