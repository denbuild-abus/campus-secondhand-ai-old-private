"""内部检索：/internal/search/text、/internal/search/image。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ..dependencies import Services, get_services, read_upload_limited, resolve_image_bytes
from ..schemas import SearchFilters, SearchItem, SearchResponse, TextSearchRequest

router = APIRouter()


@router.post("/search/text", response_model=SearchResponse)
def search_text(req: TextSearchRequest, svc: Services = Depends(get_services)):
    if not req.query or not req.query.strip():
        raise HTTPException(status_code=422, detail="query 不能为空")
    qvec = svc.encoder.encode_text(req.query.strip())
    filters = req.filters.model_dump() if req.filters else None
    if filters:
        filters = {k: v for k, v in filters.items() if v not in (None, "", [])}
    target = "text" if svc.encoder.mode == "mock" else "fusion"
    items = svc.store.search(
        qvec, top_k=max(1, min(req.top_k, 100)), filters=filters, target=target,
        exclude_ids=set(req.exclude_ids or []),
    )
    return SearchResponse(
        items=[SearchItem(product_id=i["product_id"], score=round(max(i["score"], 0.0), 6)) for i in items],
        degraded=False, mode=target,
    )


@router.post("/search/image", response_model=SearchResponse)
async def search_image(
    file: UploadFile | None = File(default=None),
    image_url: str | None = Form(default=None),
    top_k: int = Form(default=20),
    filters: str | None = Form(default=None),
    exclude_ids: str | None = Form(default=None),
    svc: Services = Depends(get_services),
):
    data: bytes | None = None
    if file is not None:
        data = await read_upload_limited(file)
    elif image_url:
        data, note = resolve_image_bytes(image_url, svc.settings)
        if data is None:
            raise HTTPException(status_code=400, detail=f"无法读取图片: {note}")
    if not data:
        raise HTTPException(status_code=422, detail="请上传图片或提供 image_url")
    try:
        qvec = svc.encoder.encode_image_bytes(data)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"图片无法解析: {e}") from e
    flt: dict[str, Any] = {}
    if filters:
        import json

        try:
            flt = json.loads(filters) or {}
        except Exception:
            flt = {}
    flt = {k: v for k, v in flt.items() if v not in (None, "", [])}
    ex: set[int] = set()
    if exclude_ids:
        for x in str(exclude_ids).split(","):
            if x.strip().isdigit():
                ex.add(int(x.strip()))
    target = "image" if svc.encoder.mode == "mock" else "fusion"
    items = svc.store.search(qvec, top_k=max(1, min(int(top_k), 100)), filters=flt, target=target, exclude_ids=ex)
    return SearchResponse(
        items=[SearchItem(product_id=i["product_id"], score=round(max(i["score"], 0.0), 6)) for i in items],
        degraded=False, mode=target,
    )
