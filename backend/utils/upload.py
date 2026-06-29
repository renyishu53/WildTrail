import uuid
from pathlib import Path
from fastapi import UploadFile, HTTPException
from config import BASE_DIR, settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

async def save_upload(upload_file: UploadFile, sub_dir: str) -> str:
    ext = Path(upload_file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"不支持的格式: {ext}")
    content = await upload_file.read()
    max_size = settings.UPLOAD_MAX_SIZE_MB * 1024 * 1024
    if len(content) > max_size:
        raise HTTPException(400, f"图片超过{settings.UPLOAD_MAX_SIZE_MB}MB限制")
    filename = f"{uuid.uuid4().hex}{ext}"
    target_dir = BASE_DIR / settings.STATIC_DIR / sub_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    with open(target_dir / filename, "wb") as f:
        f.write(content)
    return f"/{settings.STATIC_DIR}/{sub_dir}/{filename}"
