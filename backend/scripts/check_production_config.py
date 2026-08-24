"""Validate required production configuration without printing secret values."""
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings  # noqa: E402


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    required = {
        "MYSQL_PASS": settings.MYSQL_PASSWORD,
        "JWT_SECRET": settings.JWT_SECRET_KEY,
        "LLM_BASE_URL": settings.LLM_BASE_URL,
        "LLM_API_KEY": settings.LLM_API_KEY,
        "EMBEDDING_API_KEY": settings.EMBEDDING_API_KEY,
        "EMBEDDING_BASE_URL": settings.EMBEDDING_BASE_URL,
        "AMAP_API_KEY": settings.AMAP_API_KEY,
        "ALIPAY_APP_ID": settings.ALIPAY_APP_ID,
        "ALIPAY_NOTIFY_URL": settings.ALIPAY_NOTIFY_URL,
        "ALIPAY_RETURN_URL": settings.ALIPAY_RETURN_URL,
    }
    for name, value in required.items():
        if not value or "<" in value or "your-" in value.lower():
            errors.append(f"{name} missing or placeholder")
    if settings.DEBUG:
        errors.append("DEBUG must be false in production")
    if settings.JWT_SECRET_KEY in {"change-me", "[REDACTED]"}:
        warnings.append("JWT_SECRET is a known/default value; rotate it before public launch")
    sandbox_payment = "sandbox" in settings.ALIPAY_GATEWAY.lower()
    if sandbox_payment:
        warnings.append("支付宝当前为沙箱模拟支付")
    for name, value in (("ALIPAY_NOTIFY_URL", settings.ALIPAY_NOTIFY_URL), ("ALIPAY_RETURN_URL", settings.ALIPAY_RETURN_URL)):
        if value and not sandbox_payment and (not value.startswith("https://") or "localhost" in value or "natapp" in value or "<" in value):
            errors.append(f"{name} must be a real HTTPS public URL")
    if not sandbox_payment and ("localhost" in settings.FRONTEND_URL or "<" in settings.FRONTEND_URL):
        errors.append("FRONTEND_URL must be a real public URL")
    print(f"environment={settings.ENV}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print("production configuration check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
