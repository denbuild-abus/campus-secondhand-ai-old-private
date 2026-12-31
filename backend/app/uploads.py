"""图片存储：本地 uploads/images 目录，文件名 = 随机 hex + 扩展名。"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from .common import PARAM_ERROR, ApiError

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class ImageStore:
    def __init__(self, uploads_dir: Path):
        self.uploads_dir = Path(uploads_dir)
        self.images_dir = self.uploads_dir / "images"
        self.avatars_dir = self.uploads_dir / "avatars"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.avatars_dir.mkdir(parents=True, exist_ok=True)

    async def save(self, file: UploadFile, kind: str = "images", max_size: int = MAX_FILE_SIZE) -> tuple[str, str]:
        """保存上传文件，返回 (urlPath, 绝对文件路径)。urlPath 形如 /uploads/images/xxx.jpg。"""
        original = (file.filename or "").strip()
        ext = os.path.splitext(original)[1].lower()
        if ext not in ALLOWED_EXT:
            # 无扩展名时根据 content-type 猜测
            ct = (file.content_type or "").lower()
            ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif", "image/bmp": ".bmp"}.get(ct, "")
        if ext not in ALLOWED_EXT:
            raise ApiError(PARAM_ERROR, "仅支持 jpg/jpeg/png/webp/bmp/gif 格式的图片")
        data = await file.read(max_size + 1)
        if not data:
            raise ApiError(PARAM_ERROR, "上传文件为空")
        if len(data) > max_size:
            raise ApiError(PARAM_ERROR, f"图片大小不能超过 {max_size // (1024 * 1024)}MB")
        # 魔数校验，防止伪造扩展名
        if not _looks_like_image(data):
            raise ApiError(PARAM_ERROR, "文件内容不是有效图片")
        target_dir = self.avatars_dir if kind == "avatars" else self.images_dir
        name = uuid.uuid4().hex + ext
        path = target_dir / name
        path.write_bytes(data)
        return f"/uploads/{'avatars' if kind == 'avatars' else 'images'}/{name}", str(path)


def _looks_like_image(data: bytes) -> bool:
    if data.startswith(b"\xff\xd8\xff"):  # jpeg
        return True
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return True
    if data[:2] == b"BM":
        return True
    return False


def remove_local_file(url_path: str | None, uploads_dir: Path) -> None:
    """删除 /uploads/... 对应的本地文件（安全校验路径在 uploads 内）。"""
    if not url_path or not url_path.startswith("/uploads/"):
        return
    rel = url_path[len("/uploads/"):]
    try:
        base = Path(uploads_dir).resolve()
        target = (base / rel).resolve()
        if str(target).startswith(str(base)) and target.is_file():
            target.unlink()
    except Exception:
        pass
