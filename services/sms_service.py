import json
import logging
import random
import re
import uuid
from dataclasses import dataclass

import redis

from config import settings
from services.redis_service import get_redis

logger = logging.getLogger(__name__)

PHONE_PATTERN = re.compile(r"^1\d{10}$")
CODE_PATTERN = re.compile(r"^\d{4,8}$")


class SmsError(Exception):
    """Raised when SMS verification cannot proceed."""


@dataclass(frozen=True)
class SmsSendResult:
    request_id: str | None = None
    provider_code: str | None = None
    fallback_code: str | None = None


def normalize_phone(phone: str) -> str:
    value = (phone or "").strip()
    if not PHONE_PATTERN.fullmatch(value):
        raise SmsError("请输入正确的11位手机号")
    return value


def _redis_key(phone: str, suffix: str) -> str:
    return f"sms:{suffix}:{phone}"


def _get_aliyun_client():
    try:
        from alibabacloud_dypnsapi20170525.client import Client as DypnsClient
        from alibabacloud_credentials.client import Client as CredentialClient
        from alibabacloud_credentials import models as credential_models
        from alibabacloud_tea_openapi import models as open_api_models
    except ImportError as exc:
        raise SmsError("阿里云号码认证SDK未安装，请先安装后端依赖") from exc

    access_key_id = settings.ALIYUN_ACCESS_KEY_ID.strip()
    access_key_secret = settings.ALIYUN_ACCESS_KEY_SECRET.strip()
    if not access_key_id or not access_key_secret:
        raise SmsError("阿里云AccessKey未配置")

    credential = CredentialClient(
        credential_models.Config(
            type="access_key",
            access_key_id=access_key_id,
            access_key_secret=access_key_secret,
        )
    )
    config = open_api_models.Config(credential=credential)
    config.endpoint = settings.ALIYUN_DYPNS_ENDPOINT
    return DypnsClient(config)


def _template_param() -> str:
    return json.dumps(
        {"code": "##code##", "min": str(settings.SMS_TEMPLATE_MINUTES)},
        ensure_ascii=False,
    )


def _config_detail() -> str:
    return (
        f"sign_name={settings.ALIYUN_SMS_SIGN_NAME or '未配置'}, "
        f"template_code={settings.ALIYUN_SMS_TEMPLATE_CODE or '未配置'}, "
        f"scheme_name={settings.ALIYUN_SMS_SCHEME_NAME or '未配置'}"
    )


def _fallback_enabled() -> bool:
    return settings.ALIYUN_SMS_MOCK


def _make_fallback_code() -> str:
    length = max(4, min(settings.SMS_CODE_LENGTH, 8))
    return f"{random.randint(0, 10**length - 1):0{length}d}"


def _save_fallback_code(redis_client: redis.Redis, phone: str, reason: str) -> SmsSendResult:
    code = _make_fallback_code()
    try:
        redis_client.setex(_redis_key(phone, "mock_code"), settings.SMS_CODE_EXPIRE_SECONDS, code)
    except redis.RedisError as exc:
        raise SmsError("Redis未连接，暂时无法保存本地验证码") from exc
    logger.warning("Aliyun SMS fallback for %s, code=%s, reason=%s", phone, code, reason)
    return SmsSendResult(provider_code="FALLBACK", fallback_code=code)


def _send_with_aliyun(phone: str) -> SmsSendResult:
    try:
        from alibabacloud_dypnsapi20170525 import models as dypns_models
        from alibabacloud_tea_util import models as util_models
    except ImportError as exc:
        raise SmsError("阿里云号码认证SDK未安装，请先安装后端依赖") from exc

    if not settings.ALIYUN_SMS_SIGN_NAME:
        raise SmsError("短信签名未配置")
    if not settings.ALIYUN_SMS_TEMPLATE_CODE:
        raise SmsError("短信模板CODE未配置")

    request = dypns_models.SendSmsVerifyCodeRequest(
        phone_number=phone,
        scheme_name=settings.ALIYUN_SMS_SCHEME_NAME or None,
        sign_name=settings.ALIYUN_SMS_SIGN_NAME,
        template_code=settings.ALIYUN_SMS_TEMPLATE_CODE,
        template_param=_template_param(),
        code_length=settings.SMS_CODE_LENGTH,
        code_type=1,
        out_id=uuid.uuid4().hex,
    )
    try:
        response = _get_aliyun_client().send_sms_verify_code_with_options(
            request,
            util_models.RuntimeOptions(),
        )
    except Exception as exc:
        message = getattr(exc, "message", None) or str(exc) or "短信验证码发送失败"
        raise SmsError(f"阿里云短信发送失败：{message}（当前配置：{_config_detail()}）") from exc

    body = getattr(response, "body", None)
    provider_code = getattr(body, "code", None)
    success = getattr(body, "success", None)
    if provider_code != "OK" or success is False:
        message = getattr(body, "message", "短信验证码发送失败")
        raise SmsError(f"{message}（当前配置：{_config_detail()}）")

    model = getattr(body, "model", None)
    return SmsSendResult(
        request_id=getattr(body, "request_id", None) or getattr(model, "request_id", None),
        provider_code=provider_code,
    )


def _check_with_aliyun(phone: str, code: str) -> bool:
    try:
        from alibabacloud_dypnsapi20170525 import models as dypns_models
        from alibabacloud_tea_util import models as util_models
    except ImportError as exc:
        raise SmsError("阿里云号码认证SDK未安装，请先安装后端依赖") from exc

    request = dypns_models.CheckSmsVerifyCodeRequest(phone_number=phone, verify_code=code)
    try:
        response = _get_aliyun_client().check_sms_verify_code_with_options(
            request,
            util_models.RuntimeOptions(),
        )
    except Exception as exc:
        message = getattr(exc, "message", None) or str(exc) or "短信验证码校验失败"
        raise SmsError(f"阿里云验证码校验失败：{message}") from exc

    body = getattr(response, "body", None)
    if getattr(body, "code", None) != "OK" or getattr(body, "success", None) is False:
        return False
    model = getattr(body, "model", None)
    return getattr(model, "verify_result", None) == "PASS"


def send_register_code(phone: str) -> SmsSendResult:
    phone = normalize_phone(phone)
    redis_client = get_redis()
    cooldown_key = _redis_key(phone, "cooldown")

    try:
        if redis_client.exists(cooldown_key):
            ttl = redis_client.ttl(cooldown_key)
            raise SmsError(f"验证码发送过于频繁，请{max(ttl, 1)}秒后再试")
    except redis.RedisError as exc:
        raise SmsError("Redis未连接，暂时无法发送验证码") from exc

    if settings.ALIYUN_SMS_MOCK:
        result = _save_fallback_code(redis_client, phone, "mock mode")
    else:
        try:
            result = _send_with_aliyun(phone)
        except SmsError as exc:
            if not _fallback_enabled():
                raise
            result = _save_fallback_code(redis_client, phone, str(exc))

    try:
        redis_client.setex(cooldown_key, settings.SMS_SEND_COOLDOWN_SECONDS, "1")
        redis_client.setex(_redis_key(phone, "sent"), settings.SMS_CODE_EXPIRE_SECONDS, result.provider_code or "1")
    except redis.RedisError as exc:
        raise SmsError("Redis未连接，暂时无法保存验证码状态") from exc
    return result


def verify_register_code(phone: str, code: str) -> bool:
    phone = normalize_phone(phone)
    code = (code or "").strip()
    if not CODE_PATTERN.fullmatch(code):
        raise SmsError("请输入正确的短信验证码")

    redis_client = get_redis()
    try:
        provider = redis_client.get(_redis_key(phone, "sent"))
        if not provider:
            raise SmsError("请先发送短信验证码")
    except redis.RedisError as exc:
        raise SmsError("Redis未连接，暂时无法校验验证码") from exc

    expected = redis_client.get(_redis_key(phone, "mock_code"))
    if expected:
        ok = expected == code
    else:
        ok = _check_with_aliyun(phone, code)

    if ok:
        try:
            redis_client.setex(_redis_key(phone, "verified"), settings.SMS_VERIFIED_TTL_SECONDS, "1")
            redis_client.delete(_redis_key(phone, "mock_code"))
            redis_client.delete(_redis_key(phone, "sent"))
        except redis.RedisError as exc:
            raise SmsError("Redis未连接，暂时无法保存验证状态") from exc
    return ok


def consume_verified_phone(phone: str) -> None:
    if not settings.SMS_VERIFY_REQUIRED:
        return

    phone = normalize_phone(phone)
    try:
        removed = get_redis().delete(_redis_key(phone, "verified"))
    except redis.RedisError as exc:
        raise SmsError("短信验证状态读取失败，请稍后重试") from exc
    if not removed:
        raise SmsError("请先完成手机号短信验证")


def has_verified_phone(phone: str) -> bool:
    if not settings.SMS_VERIFY_REQUIRED:
        return True
    phone = normalize_phone(phone)
    try:
        return bool(get_redis().exists(_redis_key(phone, "verified")))
    except redis.RedisError as exc:
        raise SmsError("Redis未连接，暂时无法读取验证状态") from exc
