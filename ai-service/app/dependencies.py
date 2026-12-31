"""服务单例容器：编码器 / 向量库 / 文案生成器 / 推荐器。"""
from __future__ import annotations

import base64
import io
import urllib.request
from pathlib import Path

from fastapi import Request, UploadFile

from .config import Settings, get_settings
from .services.clip_encoder import MockClipEncoder, build_encoder
from .services.recommender import Recommender
from .services.vector_store import VectorStore
from .services.vlm_copywriter import VlmCopywriter

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_CONTENT_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}


class Services:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.encoder = build_encoder(self.settings)
        self.store = VectorStore(dim=self.settings.embedding_dim, storage_dir=self.settings.storage_dir)
        self.vlm = VlmCopywriter(
            base_url=self.settings.vlm_base_url,
            api_key=self.settings.vlm_api_key,
            model=self.settings.vlm_model,
            timeout=self.settings.vlm_timeout,
            retry=self.settings.vlm_retry,
        )
        self.recommender = Recommender(self.encoder, self.store, self.settings)


def get_services(request: Request) -> Services:
    return request.app.state.services


def resolve_image_bytes(image_path_or_url: str, settings: Settings) -> tuple[bytes | None, str]:
    """把 image_path_or_url 解析为图片字节。返回 (bytes|None, 描述)。"""
    s = (image_path_or_url or "").strip()
    if not s:
        return None, "empty"
    if s.startswith("data:"):
        try:
            header, b64 = s.split(",", 1)
            mime = header.split(";")[0].replace("data:", "") or "image/jpeg"
            return base64.b64decode(b64), mime
        except Exception:
            return None, "bad data url"
    if s.startswith("http://") or s.startswith("https://"):
        try:
            req = urllib.request.Request(s, headers={"User-Agent": "secondhand-ai-service"})
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310
                data = resp.read(MAX_IMAGE_BYTES + 1)
                ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0]
            if len(data) > MAX_IMAGE_BYTES:
                return None, "too large"
            return data, ctype
        except Exception as e:  # noqa: BLE001
            return None, f"download failed: {e}"
    candidate: Path | None = None
    if s.startswith("/uploads/"):
        candidate = Path(settings.uploads_dir) / s[len("/uploads/"):]
    else:
        p = Path(s)
        if p.is_absolute():
            candidate = p
        else:
            for base in (settings.uploads_dir, Path(settings.uploads_dir).parent, settings.storage_dir):
                cand = (Path(base) / s).resolve()
                if cand.exists():
                    candidate = cand
                    break
    if candidate is None:
        return None, "not found"
    try:
        cand = candidate.resolve()
        if not cand.exists() or not cand.is_file():
            return None, "not found"
        data = cand.read_bytes()
        ext = cand.suffix.lower()
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
        return data, mime
    except Exception as e:  # noqa: BLE001
        return None, str(e)


async def read_upload_limited(file: UploadFile) -> bytes:
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        from fastapi import HTTPException

        raise HTTPException(status_code=413, detail="图片过大，最大 5MB")
    return data


__all__ = [
    "Services", "MockClipEncoder", "get_services", "resolve_image_bytes", "read_upload_limited",
    "MAX_IMAGE_BYTES", "ALLOWED_CONTENT_TYPES", "ALLOWED_EXT",
]
