"""
Shared image upload routes.
"""
from fastapi import APIRouter, File, Query, UploadFile

from utils.response import success
from utils.upload import save_upload

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

ALLOWED_SCENES = {
    "home": "home",
    "routes": "routes",
    "products": "products",
    "secondhand": "secondhand",
}


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    scene: str = Query(default="products"),
):
    sub_dir = ALLOWED_SCENES.get(scene, "products")
    url = await save_upload(file, sub_dir)
    return success({"url": url}, "图片上传成功")
