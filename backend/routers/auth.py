from pathlib import Path
from typing import Literal
import hashlib
import html

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from config import settings
from models import get_db
from models.user import User, UserIdentity, UserRole, UserStatus
from services.auth_service import (
    blacklist_token,
    create_access_token,
    create_refresh_token,
    refresh_access_token,
)
from services.sms_service import (
    SmsError,
    consume_verified_phone,
    has_verified_phone,
    normalize_phone,
    send_register_code,
    verify_register_code,
)
from utils.response import error, success
from utils.security import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["认证"])

AVATAR_COLORS = [
    ("#0f766e", "#ccfbf1"),
    ("#15803d", "#dcfce7"),
    ("#b45309", "#fef3c7"),
    ("#be123c", "#ffe4e6"),
    ("#4338ca", "#e0e7ff"),
    ("#0369a1", "#e0f2fe"),
]


class RegisterBody(BaseModel):
    username: str
    password: str
    phone: str
    sms_code: str
    identity: Literal["beginner", "senior"] = "beginner"


class LoginBody(BaseModel):
    username: str
    password: str


class SmsLoginBody(BaseModel):
    phone: str
    code: str


class RefreshBody(BaseModel):
    refresh_token: str


class SmsSendBody(BaseModel):
    phone: str


class SmsCheckBody(BaseModel):
    phone: str
    code: str


def _ensure_default_avatar(user: User, db: Session) -> None:
    """Create a deterministic local SVG avatar for users without a custom avatar."""
    if user.avatar:
        return

    try:
        digest = hashlib.md5(user.username.encode("utf-8")).hexdigest()
        bg, fg = AVATAR_COLORS[int(digest[:2], 16) % len(AVATAR_COLORS)]
        initials = html.escape(user.username.strip()[:2].upper() or "U")
        avatar_dir = Path(__file__).resolve().parent.parent / "static" / "avatars"
        avatar_dir.mkdir(parents=True, exist_ok=True)
        filename = f"default-{digest[:12]}.svg"
        avatar_path = avatar_dir / filename
        if not avatar_path.exists():
            avatar_path.write_text(
                (
                    '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">'
                    f'<rect width="160" height="160" rx="80" fill="{bg}"/>'
                    '<circle cx="112" cy="36" r="34" fill="rgba(255,255,255,0.2)"/>'
                    f'<text x="80" y="94" text-anchor="middle" font-family="Arial, sans-serif" '
                    f'font-size="54" font-weight="700" fill="{fg}">{initials}</text>'
                    "</svg>"
                ),
                encoding="utf-8",
            )

        user.avatar = f"/static/avatars/{filename}"
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()


def _user_payload(user: User) -> dict:
    role = user.role.value if hasattr(user.role, "value") else user.role
    identity = user.identity.value if hasattr(user.identity, "value") else user.identity
    status = user.status.value if hasattr(user.status, "value") else user.status
    return {
        "id": user.id,
        "username": user.username,
        "phone": user.phone,
        "role": role,
        "identity": identity,
        "avatar": user.avatar,
        "contact": user.contact,
        "status": status,
    }


@router.post("/sms/send")
def send_sms_code(body: SmsSendBody, db: Session = Depends(get_db)):
    """发送注册短信验证码。"""
    try:
        phone = normalize_phone(body.phone)
    except SmsError as exc:
        return error(400, str(exc))

    try:
        phone_exists = db.query(User).filter(User.phone == phone).first()
    except Exception:
        return error(500, "数据库连接异常，暂时无法发送验证码")
    if phone_exists:
        return error(400, "手机号已被注册")

    try:
        result = send_register_code(phone)
    except SmsError as exc:
        return error(400, str(exc))
    except Exception:
        return error(500, "验证码发送失败，请检查阿里云短信配置")

    return success(
        {
            "cooldown": settings.SMS_SEND_COOLDOWN_SECONDS,
            "request_id": result.request_id,
            "provider_code": result.provider_code,
        },
        "验证码已发送",
    )


@router.post("/sms/check")
def check_sms_code(body: SmsCheckBody):
    """校验短信验证码，校验成功后注册接口可在短时间内消费该手机号。"""
    try:
        ok = verify_register_code(body.phone, body.code)
    except SmsError as exc:
        return error(400, str(exc))
    except Exception:
        return error(500, "验证码校验失败，请检查阿里云短信配置")
    if not ok:
        return error(400, "验证码错误或已过期")
    return success({"verified": True}, "手机号验证成功")


@router.post("/sms/login/send")
def send_login_sms_code(body: SmsSendBody, db: Session = Depends(get_db)):
    """Send a login SMS code to an existing user phone."""
    try:
        phone = normalize_phone(body.phone)
    except SmsError as exc:
        return error(400, str(exc))

    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        return error(404, "该手机号尚未注册")
    if user.status == UserStatus.BANNED:
        return error(403, "账号已被封禁")

    try:
        result = send_register_code(phone)
    except SmsError as exc:
        return error(400, str(exc))
    except Exception:
        return error(500, "验证码发送失败，请检查阿里云短信配置")

    return success(
        {
            "cooldown": settings.SMS_SEND_COOLDOWN_SECONDS,
            "request_id": result.request_id,
            "provider_code": result.provider_code,
        },
        "验证码已发送",
    )


@router.post("/register")
def register(body: RegisterBody, db: Session = Depends(get_db)):
    """用户注册。管理员账号必须由系统创建，普通用户注册需短信验证。"""
    username = body.username.strip()
    try:
        phone = normalize_phone(body.phone)
    except SmsError as exc:
        return error(400, str(exc))

    if username.lower() == "admin":
        return error(400, "该用户名已被系统保留")
    if len(username) < 2 or len(username) > 50:
        return error(400, "用户名长度需为2-50个字符")
    if len(body.password) < 6:
        return error(400, "密码至少6个字符")

    try:
        if not has_verified_phone(phone) and not verify_register_code(phone, body.sms_code):
            return error(400, "验证码错误或已过期")
        consume_verified_phone(phone)
    except SmsError as exc:
        return error(400, str(exc))
    except Exception:
        return error(500, "验证码状态读取失败，请稍后重试")

    if db.query(User).filter(User.username == username).first():
        return error(400, "用户名已存在")
    if db.query(User).filter(User.phone == phone).first():
        return error(400, "手机号已被注册")

    identity_map = {
        "beginner": UserIdentity.BEGINNER,
        "senior": UserIdentity.SENIOR,
    }
    user = User(
        username=username,
        password_hash=hash_password(body.password),
        phone=phone,
        identity=identity_map[body.identity],
        role=UserRole.USER,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _ensure_default_avatar(user, db)

    payload = _user_payload(user)
    access_token = create_access_token(user.id, payload["role"], payload["identity"])
    refresh_token = create_refresh_token(user.id)

    return success(
        {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": payload,
        },
        "注册成功",
    )


@router.post("/login")
def login(body: LoginBody, db: Session = Depends(get_db)):
    """用户名密码登录。"""
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.password_hash):
        return error(400, "用户名或密码错误")
    if user.status == UserStatus.BANNED:
        return error(403, "账号已被封禁")

    _ensure_default_avatar(user, db)
    payload = _user_payload(user)
    access_token = create_access_token(user.id, payload["role"], payload["identity"])
    refresh_token = create_refresh_token(user.id)

    return success(
        {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "redirect_hint": "/admin" if payload["role"] == "admin" else "/",
            "user": payload,
        },
        "登录成功",
    )


@router.post("/login/sms")
def sms_login(body: SmsLoginBody, db: Session = Depends(get_db)):
    """Login with phone number and SMS verification code."""
    try:
        phone = normalize_phone(body.phone)
    except SmsError as exc:
        return error(400, str(exc))

    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        return error(404, "该手机号尚未注册")
    if user.status == UserStatus.BANNED:
        return error(403, "账号已被封禁")

    try:
        if not verify_register_code(phone, body.code):
            return error(400, "验证码错误或已过期")
    except SmsError as exc:
        return error(400, str(exc))
    except Exception:
        return error(500, "验证码校验失败，请检查阿里云短信配置")

    _ensure_default_avatar(user, db)
    payload = _user_payload(user)
    access_token = create_access_token(user.id, payload["role"], payload["identity"])
    refresh_token = create_refresh_token(user.id)

    return success(
        {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "redirect_hint": "/admin" if payload["role"] == "admin" else "/",
            "user": payload,
        },
        "登录成功",
    )


@router.post("/logout")
def logout(request: Request):
    """退出登录，并将当前access token加入黑名单。"""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        blacklist_token(auth_header[7:])
    return success(msg="已退出登录")


@router.post("/refresh")
def refresh(body: RefreshBody, db: Session = Depends(get_db)):
    """使用refresh token刷新access token。"""
    user_id = refresh_access_token(body.refresh_token)
    if user_id is None:
        return error(401, "刷新令牌无效或已过期")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return error(401, "用户不存在")
    if user.status == UserStatus.BANNED:
        return error(403, "账号已被封禁")

    payload = _user_payload(user)
    access_token = create_access_token(user.id, payload["role"], payload["identity"])
    return success({"access_token": access_token}, "令牌刷新成功")


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    """获取当前登录用户信息。"""
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user:
        return error(404, "用户不存在")
    _ensure_default_avatar(user, db)
    return success(_user_payload(user))
