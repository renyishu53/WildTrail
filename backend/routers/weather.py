"""行前环境信息接口 —— 天气与定位

前端不直接携带高德 Web Service Key；所有高德调用、缓存、
结构化转换、户外建议规则均在后端完成。
"""
import logging

from fastapi import APIRouter, Query

import services.weather_service as ws
from utils.response import error, success

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/weather/current")
async def weather_current(city: str = Query(..., min_length=1, max_length=30)):
    """当前天气 + 户外建议（侧边栏紧凑卡片用）。"""
    try:
        bundle = await ws.get_weather_bundle(city)
    except ValueError as e:
        return error(400, str(e))
    except Exception as e:  # noqa: BLE001 - 高德不可用时降级提示
        logger.warning("天气查询失败 city=%s: %s", city, e)
        return error(503, "天气服务暂时不可用，请稍后再试")
    return success({
        "location": bundle["location"],
        "weather": bundle["weather"],
        "advice": bundle["advice"],
        "source": bundle["source"],
        "updated_at": bundle["updated_at"],
    })


@router.get("/api/weather/forecast")
async def weather_forecast(city: str = Query(..., min_length=1, max_length=30)):
    """未来3天预报。"""
    try:
        adcode = await ws._resolve_adcode(city)
        forecast = await ws._fetch_forecast(adcode)
    except Exception as e:  # noqa: BLE001
        logger.warning("预报查询失败 city=%s: %s", city, e)
        return error(503, "天气预报服务暂时不可用，请稍后再试")
    return success({"forecast": forecast, "source": ws.WEATHER_SOURCE})


@router.get("/api/weather/bundle")
async def weather_bundle(
    city: str = Query(..., min_length=1, max_length=40),
    scenic: str | None = Query(None, max_length=40),
):
    """行前环境信息聚合（路线详情目的地环境卡用）。"""
    try:
        bundle = await ws.get_weather_bundle(city, scenic=scenic)
    except ValueError as e:
        return error(400, str(e))
    except Exception as e:  # noqa: BLE001
        logger.warning("环境信息聚合失败 city=%s: %s", city, e)
        return error(503, "环境信息服务暂时不可用，请稍后再试")
    return success(bundle)


@router.get("/api/location/reverse-geocode")
async def location_reverse(
    longitude: float = Query(..., ge=-180, le=180),
    latitude: float = Query(..., ge=-90, le=90),
):
    """浏览器 GPS 经纬度 → 省市区（24h 缓存）。"""
    try:
        location = await ws.reverse_geocode(longitude, latitude)
    except Exception as e:  # noqa: BLE001
        logger.warning("逆地理编码失败: %s", e)
        return error(503, "定位解析服务暂时不可用")
    if location is None:
        return error(404, "无法解析该经纬度，请确认定位在中国大陆境内")
    return success(location)


@router.get("/api/location/resolve")
async def location_resolve(keyword: str = Query(..., min_length=1, max_length=40)):
    """城市/景区名 → 结构化位置（手动切换地点用）。"""
    try:
        location = await ws.resolve_location(keyword)
    except Exception as e:  # noqa: BLE001
        logger.warning("地点解析失败 keyword=%s: %s", keyword, e)
        return error(503, "地点解析服务暂时不可用")
    if location is None:
        return error(404, f"未找到「{keyword}」，请输入中国大陆城市或景区名称")
    return success(location)


@router.get("/api/location/ip")
async def location_ip():
    """IP 粗略定位（第三级降级）。"""
    try:
        location = await ws.ip_location()
    except Exception as e:  # noqa: BLE001
        logger.warning("IP定位失败: %s", e)
        return error(503, "IP定位服务暂时不可用")
    if location is None:
        return error(404, "无法通过IP定位，请手动选择城市")
    return success(location)
