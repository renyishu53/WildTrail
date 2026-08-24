"""行前环境信息服务 —— 天气/定位结构化转换与户外建议规则

职责（前后端分工中的后端部分）：
- 保存高德 Key，浏览器不直接接触 Web Service Key；
- 调用天气、地理编码、逆地理编码、IP 定位接口；
- 统一转换数据结构、记录来源与更新时间；
- Redis 缓存（当前天气10分钟/预报60分钟/地理类24小时）；
- 户外建议由后端规则生成，不交给前端或 LLM 自由判断；
- 接口失败时降级返回可读错误，不阻断页面。
"""
import logging
import re
from datetime import datetime, timedelta, timezone

from ai.tools.amap_tools import _amap_get, _geocode_raw, _resolve_adcode
from services.redis_service import cache_hotspot, get_hotspot

logger = logging.getLogger(__name__)

BJT = timezone(timedelta(hours=8))

CACHE_TTL_CURRENT = 600    # 当前天气 10 分钟
CACHE_TTL_FORECAST = 3600  # 未来预报 60 分钟
CACHE_TTL_GEO = 86400      # 逆地理编码/城市解析 24 小时

WEATHER_SOURCE = "高德天气"

# ─── 降雨概率估算（高德天气接口不提供降水概率，按现象规则估算） ──

_RAIN_PROBABILITY = {
    "暴雨": 90, "大暴雨": 95, "雷阵雨": 80, "雷雨": 85, "雷阵雨伴有冰雹": 90,
    "大雨": 80, "中雨": 70, "小雨": 50, "阵雨": 60, "毛毛雨": 40, "细雨": 40,
    "雨夹雪": 60, "雪": 50, "小雪": 40, "中雪": 50, "大雪": 70,
    "阴": 30, "多云": 20, "晴": 10, "少云": 10, "晴间多云": 15,
}

_STORM_KEYWORDS = ("雷", "暴雨", "大暴雨")
_RAIN_KEYWORDS = ("雨", "雪")


def _estimate_rain_prob(weather_text: str) -> int:
    """按天气现象估算降雨概率（百分比，规则生成）。"""
    if weather_text in _RAIN_PROBABILITY:
        return _RAIN_PROBABILITY[weather_text]
    for keyword, prob in (("暴雨", 90), ("雷", 80), ("大雨", 80), ("中雨", 70), ("雨", 50), ("雪", 50)):
        if keyword in (weather_text or ""):
            return prob
    return 10


def _parse_wind_power(power: str | None) -> int:
    """高德风力字段形如 '≤3' / '3' / '6-7'，取最大数字。"""
    if not power:
        return 0
    nums = re.findall(r"\d+", str(power))
    return max((int(n) for n in nums), default=0)


def build_outdoor_advice(current: dict | None, forecast: list[dict] | None = None) -> list[str]:
    """户外建议规则引擎：阈值判断全部在后端，前端只展示。"""
    advice: list[str] = []
    if not current:
        return advice

    weather_text = current.get("weather") or ""
    temp = current.get("temperature")
    wind = _parse_wind_power(current.get("wind_power"))
    prob = current.get("precipitation_probability") or 0

    if any(k in weather_text for k in _STORM_KEYWORDS):
        advice.append("雷暴天气，避免登高和露营")
    if prob >= 60:
        advice.append("降雨概率较大，建议携带雨具，关注山洪和滑坡风险")
    elif any(k in weather_text for k in _RAIN_KEYWORDS):
        advice.append("有降水，建议携带雨具")
    if temp is not None and temp >= 32:
        advice.append("高温，注意补水和防晒，避开正午时段")
    if temp is not None and temp <= 0:
        advice.append("低温天气，注意防寒保暖")
    if wind >= 6:
        advice.append("大风天气，谨慎前往山脊、高地")
    if not advice and weather_text in ("晴", "少云", "晴间多云", "多云") and temp is not None and 10 <= temp <= 30:
        advice.append("天气良好，适合短途徒步")
    return advice[:3]


def _now_iso() -> str:
    return datetime.now(BJT).isoformat(timespec="seconds")


# ─── 定位解析 ────────────────────────────────────────────────

async def resolve_location(keyword: str) -> dict | None:
    """地名/景区名 → 结构化位置（24h 缓存）。"""
    key = f"env:resolve:{keyword}"
    cached = get_hotspot(key)
    if cached:
        return cached
    geo = await _geocode_raw(keyword)
    if geo is None:
        return None
    lng, _, lat = (geo.get("location") or "").partition(",")
    payload = {
        "name": keyword,
        "province": geo.get("province"),
        "city": geo.get("city") or geo.get("province"),
        "district": geo.get("district"),
        "longitude": float(lng) if lng else None,
        "latitude": float(lat) if lat else None,
        "adcode": geo.get("adcode"),
        "source": "amap_geocode",
    }
    cache_hotspot(key, payload, CACHE_TTL_GEO)
    return payload


async def reverse_geocode(longitude: float, latitude: float) -> dict | None:
    """经纬度 → 省市区/格式化地址（24h 缓存）。"""
    key = f"env:regeo:{round(longitude, 4)}:{round(latitude, 4)}"
    cached = get_hotspot(key)
    if cached:
        return cached
    data = await _amap_get(
        "/v3/geocode/regeo",
        {"location": f"{longitude},{latitude}", "extensions": "base"},
    )
    regeo = (data.get("regeocode") or {})
    comp = regeo.get("addressComponent") or {}
    if not comp:
        return None
    payload = {
        "name": regeo.get("formatted_address") or comp.get("district") or comp.get("city"),
        "province": comp.get("province"),
        "city": comp.get("city") or comp.get("province"),
        "district": comp.get("district"),
        "longitude": longitude,
        "latitude": latitude,
        "adcode": comp.get("adcode"),
        "source": "browser_gps",
    }
    cache_hotspot(key, payload, CACHE_TTL_GEO)
    return payload


async def ip_location() -> dict | None:
    """IP 粗略定位（精度低，仅作第三级降级）。"""
    key = "env:ip:current"
    cached = get_hotspot(key)
    if cached:
        return cached
    data = await _amap_get("/v3/ip", {})
    city = data.get("city")
    if not city:
        return None
    payload = {
        "name": city,
        "province": data.get("province"),
        "city": city,
        "district": None,
        "longitude": None,
        "latitude": None,
        "adcode": data.get("adcode"),
        "source": "ip",
    }
    cache_hotspot(key, payload, 3600)
    return payload


# ─── 天气结构化 ──────────────────────────────────────────────

async def _fetch_current(adcode: str) -> dict | None:
    key = f"env:weather:{adcode}:current"
    cached = get_hotspot(key)
    if cached:
        return cached
    data = await _amap_get("/v3/weather/weatherInfo", {"city": adcode, "extensions": "base"})
    lives = data.get("lives") or []
    if not lives:
        return None
    live = lives[0]
    weather_text = live.get("weather") or ""
    payload = {
        "temperature": int(live.get("temperature") or 0),
        "weather": weather_text,
        "wind_direction": live.get("winddirection"),
        "wind_power": live.get("windpower"),
        "humidity": int(live.get("humidity") or 0),
        "precipitation_probability": _estimate_rain_prob(weather_text),
        "report_time": live.get("reporttime"),
    }
    cache_hotspot(key, payload, CACHE_TTL_CURRENT)
    return payload


async def _fetch_forecast(adcode: str) -> list[dict]:
    key = f"env:weather:{adcode}:forecast"
    cached = get_hotspot(key)
    if cached:
        return cached
    data = await _amap_get("/v3/weather/weatherInfo", {"city": adcode, "extensions": "all"})
    forecasts = data.get("forecasts") or []
    casts = (forecasts[0].get("casts") or []) if forecasts else []
    payload = [
        {
            "date": c.get("date"),
            "week": c.get("week"),
            "day_weather": c.get("dayweather"),
            "night_weather": c.get("nightweather"),
            "day_temp": int(c.get("daytemp") or 0),
            "night_temp": int(c.get("nighttemp") or 0),
            "day_wind": c.get("daypower"),
            "precipitation_probability": _estimate_rain_prob(c.get("dayweather") or ""),
        }
        for c in casts[:3]
    ]
    cache_hotspot(key, payload, CACHE_TTL_FORECAST)
    return payload


def _scenic_status(scenic: str | None) -> dict | None:
    """景区状态：复用人工维护兜底数据（第二阶段再接官方 API/RSS）。"""
    if not scenic:
        return None
    from ai.tools.scenic_notice_tools import SCENIC_NOTICES

    for name, info in SCENIC_NOTICES.items():
        if name in scenic or scenic in name:
            return {
                "name": name,
                "status": "正常开放（参考）",
                "notices": (info.get("notices") or [])[:2],
                "data_time": info.get("data_time"),
                "official_channel": info.get("official_channel"),
            }
    return None


async def get_weather_bundle(city: str, scenic: str | None = None) -> dict:
    """行前环境信息聚合：位置 + 当前天气 + 预报 + 建议 + 景区状态。"""
    location = await resolve_location(city)
    if location is None:
        raise ValueError(f"无法定位「{city}」，请检查城市/景区名称")

    adcode = location.get("adcode")
    current = await _fetch_current(adcode) if adcode else None
    forecast = await _fetch_forecast(adcode) if adcode else []

    return {
        "location": location,
        "weather": current,
        "forecast": forecast,
        "advice": build_outdoor_advice(current),
        "scenic": _scenic_status(scenic),
        "source": WEATHER_SOURCE,
        "updated_at": _now_iso(),
    }
