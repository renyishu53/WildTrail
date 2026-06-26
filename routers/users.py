"""
用户路由 - 个人信息、身份切换、收藏管理
"""
from fastapi import APIRouter, Depends, Request, Query, UploadFile, File
from pydantic import BaseModel
from typing import Literal
from sqlalchemy.orm import Session

from models import get_db
from models.user import User, UserStatus, UserIdentity
from models.favorite import Favorite, FavoriteType
from models.route import HikingRoute
from models.product import Product
from models.qa import QA
from models.buddy import HikingBuddy
from utils.response import success, error, to_beijing_time
from utils.upload import save_upload
from services.auth_service import create_access_token
from services.notification_service import create_post_interaction_notification

router = APIRouter(prefix="/api/users", tags=["用户"])


class ProfileUpdateBody(BaseModel):
    avatar: str = ""
    contact: str = ""
    contact_info: str = ""


class IdentityUpdateBody(BaseModel):
    identity: Literal["senior", "beginner"]


class FavoriteBody(BaseModel):
    target_type: Literal["route", "product", "qa", "buddy", "secondhand"]
    target_id: int


# ─── 辅助函数 ─────────────────────────────────────────────

def _enum_str(val):
    return val.value if hasattr(val, 'value') else val


# ─── 接口 ─────────────────────────────────────────────────

@router.get("/profile")
def get_profile(request: Request, db: Session = Depends(get_db)):
    """获取当前用户资料"""
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user:
        return error(404, "用户不存在")

    return success({
        "id": user.id,
        "username": user.username,
        "phone": user.phone,
        "role": _enum_str(user.role),
        "identity": _enum_str(user.identity),
        "avatar": user.avatar,
        "contact": user.contact,
        "status": _enum_str(user.status),
        "created_at": to_beijing_time(user.created_at),
    })


@router.put("/profile")
def update_profile(
    body: ProfileUpdateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """更新用户资料（头像/联系方式）"""
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user:
        return error(404, "用户不存在")

    if body.avatar:
        user.avatar = body.avatar
    contact = body.contact or body.contact_info
    if contact:
        user.contact = contact

    db.commit()

    return success({
        "avatar": user.avatar,
        "contact": user.contact,
    }, "资料更新成功")


@router.post("/profile/avatar")
async def upload_avatar(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user:
        return error(404, "\u7528\u6237\u4e0d\u5b58\u5728")

    url = await save_upload(file, "avatars")
    user.avatar = url
    db.commit()
    return success({"avatar": url}, "\u5934\u50cf\u4e0a\u4f20\u6210\u529f")


@router.put("/identity")
def update_identity(
    body: IdentityUpdateBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """切换用户身份（senior/beginner），返回新的access_token"""
    identity_map = {"senior": UserIdentity.SENIOR, "beginner": UserIdentity.BEGINNER}
    user_identity = identity_map[body.identity]  # Pydantic Literal 已保证值有效

    user = db.query(User).filter(User.id == request.state.user_id).first()
    if not user:
        return error(404, "用户不存在")

    user.identity = user_identity
    db.commit()

    role_str = _enum_str(user.role)
    new_token = create_access_token(user.id, role_str, body.identity)

    return success({
        "access_token": new_token,
        "identity": body.identity,
    }, "身份切换成功")


@router.get("/favorites")
def get_favorites(request: Request, db: Session = Depends(get_db)):
    """获取我的收藏列表（含目标摘要信息）"""
    favs = db.query(Favorite).filter(
        Favorite.user_id == request.state.user_id,
    ).order_by(Favorite.created_at.desc()).all()

    result = []
    for fav in favs:
        item = {
            "id": fav.id,
            "target_type": _enum_str(fav.target_type),
            "target_id": fav.target_id,
            "created_at": to_beijing_time(fav.created_at),
            "target_info": None,
        }

        # 获取目标摘要信息
        if fav.target_type == FavoriteType.ROUTE:
            target = db.query(HikingRoute).filter(HikingRoute.id == fav.target_id).first()
            if target:
                item["target_info"] = {
                    "title": target.title,
                    "cover_image": target.cover_image,
                    "difficulty": _enum_str(target.difficulty),
                    "region": target.region,
                }
        elif fav.target_type == FavoriteType.PRODUCT:
            target = db.query(Product).filter(Product.id == fav.target_id).first()
            if target:
                item["target_info"] = {
                    "name": target.name,
                    "price": target.price,
                    "images": target.images,
                    "is_secondhand": target.is_secondhand,
                }
        elif fav.target_type == FavoriteType.QA:
            target = db.query(QA).filter(QA.id == fav.target_id).first()
            if target:
                item["target_info"] = {
                    "title": target.title,
                    "type": _enum_str(target.type),
                    "category": _enum_str(target.category),
                }
        elif fav.target_type == FavoriteType.SECONDHAND:
            target = db.query(Product).filter(Product.id == fav.target_id).first()
            if target:
                item["target_info"] = {
                    "name": target.name,
                    "price": target.price,
                    "images": target.images,
                    "is_secondhand": target.is_secondhand,
                }
        elif fav.target_type == FavoriteType.BUDDY:
            target = db.query(HikingBuddy).filter(HikingBuddy.id == fav.target_id).first()
            if target:
                item["target_info"] = {
                    "title": target.custom_route or "????",
                    "departure_date": target.departure_date.isoformat() if target.departure_date else None,
                    "status": _enum_str(target.status),
                }

        result.append(item)

    return success(result)


@router.post("/favorites")
def add_favorite(
    body: FavoriteBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """Add a favorite and notify the content owner."""
    type_map = {
        "route": FavoriteType.ROUTE,
        "product": FavoriteType.PRODUCT,
        "qa": FavoriteType.QA,
        "buddy": FavoriteType.BUDDY,
        "secondhand": FavoriteType.SECONDHAND,
    }
    fav_type = type_map[body.target_type]

    existing = db.query(Favorite).filter(
        Favorite.user_id == request.state.user_id,
        Favorite.target_type == fav_type,
        Favorite.target_id == body.target_id,
    ).first()
    if existing:
        return error(400, "??????????")

    target_owner_id = None
    target_label = ""
    if body.target_type == "route":
        target = db.query(HikingRoute).filter(HikingRoute.id == body.target_id).first()
        if target:
            target_owner_id = target.publisher_id
            target_label = target.title
    elif body.target_type == "qa":
        target = db.query(QA).filter(QA.id == body.target_id).first()
        if target:
            target_owner_id = target.author_id
            target_label = target.title
    elif body.target_type in ("product", "secondhand"):
        target = db.query(Product).filter(Product.id == body.target_id).first()
        if target:
            target_owner_id = target.seller_id
            target_label = target.name
    elif body.target_type == "buddy":
        target = db.query(HikingBuddy).filter(HikingBuddy.id == body.target_id).first()
        if target:
            target_owner_id = target.publisher_id
            target_label = target.custom_route or "????"

    fav = Favorite(
        user_id=request.state.user_id,
        target_type=fav_type,
        target_id=body.target_id,
    )
    db.add(fav)
    db.commit()
    db.refresh(fav)

    if target_owner_id and target_owner_id != request.state.user_id:
        try:
            create_post_interaction_notification(
                db=db,
                user_id=target_owner_id,
                event="favorite",
                target_type=body.target_type,
                target_id=body.target_id,
                title="内容被收藏",
                content=f"您发布的内容《{target_label or body.target_id}》被用户收藏了。",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Create favorite notification failed: %s", exc)

    return success({"id": fav.id}, "????")


@router.delete("/favorites/{fav_id}")
def remove_favorite(
    fav_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """取消收藏"""
    fav = db.query(Favorite).filter(
        Favorite.id == fav_id,
        Favorite.user_id == request.state.user_id,
    ).first()
    if not fav:
        return error(404, "收藏记录不存在或无权操作")

    db.delete(fav)
    db.commit()

    return success(msg="已取消收藏")
