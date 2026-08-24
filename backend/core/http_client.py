"""山野智行 — 共享异步 HTTP 客户端

为 AI 工具（高德天气/地理编码/POI/路线规划、景区公告适配器等）提供
统一的出站 HTTP 能力：

- 进程内单例 httpx.AsyncClient，避免每次调用重建连接池；
- 统一超时（连接/读取可配置），防止工具调用拖垮 SSE 会话；
- 单次重试（仅针对可安全重试的网络错误），降低外部 API 抖动影响；
- 调用审计日志：记录 URL、状态码、耗时。

Redis 不可用或外部服务失败时由调用方自行降级，本模块不抛出业务异常。
"""
import logging
import time
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)

_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """获取进程级共享的异步 HTTP 客户端（懒加载单例）。"""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                settings.AMAP_HTTP_TIMEOUT,
                connect=settings.AMAP_HTTP_TIMEOUT,
            ),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            headers={"User-Agent": "shanye-zhixing-ai/1.0"},
        )
    return _client


async def close_http_client() -> None:
    """应用关停时释放共享客户端。"""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    retries: int = 1,
) -> dict[str, Any]:
    """GET 请求并解析 JSON，带审计日志与单次重试。

    Raises:
        httpx.HTTPError: 网络层失败（重试耗尽后）。
        ValueError: 响应不是合法 JSON。
    """
    client = get_http_client()
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        start = time.perf_counter()
        try:
            response = await client.get(url, params=params)
            elapsed = (time.perf_counter() - start) * 1000
            logger.info(
                "HTTP GET %s status=%s elapsed=%.0fms attempt=%d",
                url, response.status_code, elapsed, attempt + 1,
            )
            return response.json()
        except (httpx.TransportError, ValueError) as exc:
            last_error = exc
            logger.warning("HTTP GET %s 失败(第%d次): %s", url, attempt + 1, exc)
    raise last_error  # type: ignore[misc]
