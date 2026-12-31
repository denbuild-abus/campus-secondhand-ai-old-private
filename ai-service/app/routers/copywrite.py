"""AI 文案：/internal/ai/generate-copy。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ..dependencies import Services, get_services, read_upload_limited, resolve_image_bytes
from ..schemas import CopywriteResponse

router = APIRouter()


@router.post("/ai/generate-copy", response_model=CopywriteResponse)
async def generate_copy(
    file: UploadFile | None = File(default=None),
    image_url: str | None = Form(default=None),
    style: str = Form(default="简洁"),
    hint: str = Form(default=""),
    category_hint: str | None = Form(default=None),
    condition_hint: str | None = Form(default=None),
    svc: Services = Depends(get_services),
):
    data: bytes | None = None
    mime = "image/jpeg"
    if file is not None:
        data = await read_upload_limited(file)
        mime = file.content_type or "image/jpeg"
    elif image_url:
        data, mime = resolve_image_bytes(image_url, svc.settings)
        if data is None:
            raise HTTPException(status_code=400, detail=f"无法读取图片: {mime}")
    if data is None:
        raise HTTPException(status_code=422, detail="需要上传图片或提供 image_url")
    result = svc.vlm.generate(
        data, mime=mime, style=style or "简洁", hint=hint or "",
        category_hint=category_hint, condition_hint=condition_hint,
    )
    return CopywriteResponse(**result)
