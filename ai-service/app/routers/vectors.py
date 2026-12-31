"""向量管理：/internal/vectors/upsert、/internal/vectors/{id}、批量重建。"""
from __future__ import annotations

import io
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from PIL import Image, ImageDraw

from ..dependencies import Services, get_services, resolve_image_bytes
from ..schemas import VectorUpsertRequest, VectorUpsertResponse
from ..services.clip_encoder import normalize

router = APIRouter()


def _placeholder_image(text: str = "闲置") -> bytes:
    img = Image.new("RGB", (256, 256), (226, 232, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([48, 64, 208, 192], outline=(148, 163, 184), width=4)
    d.line([64, 176, 112, 132, 148, 160, 176, 124, 196, 140], fill=(148, 163, 184), width=5)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def upsert_product(svc: Services, req: VectorUpsertRequest) -> dict[str, Any]:
    settings = svc.settings
    data, desc = resolve_image_bytes(req.image_path_or_url, settings)
    image_found = data is not None
    if data is not None:
        try:
            img_vec = svc.encoder.encode_image(Image.open(io.BytesIO(data)))
        except Exception:  # noqa: BLE001
            data = None
            image_found = False
    if data is None:
        img_vec = svc.encoder.encode_image(Image.open(io.BytesIO(_placeholder_image(req.title))))
    text = " ".join(x for x in [req.title, req.category_name or "", req.description] if x).strip()
    txt_vec = svc.encoder.encode_text(text)
    if svc.encoder.mode == "clip":
        fusion = normalize(settings.fusion_image_weight * img_vec + settings.fusion_text_weight * txt_vec)
    else:
        # mock 模式下图文处于正交子空间：融合向量同样做加权，但两路检索分别走 image / text 目标列
        fusion = normalize(settings.fusion_image_weight * img_vec + settings.fusion_text_weight * txt_vec)
    meta = {
        "title": req.title,
        "description": req.description,
        "category_id": req.category_id,
        "category_name": req.category_name,
        "price": req.price,
        "condition_level": req.condition_level,
        "status": req.status or "ON_SALE",
        "image_found": image_found,
        "updated_at": __import__("time").time(),
    }
    svc.store.upsert(req.product_id, img_vec, txt_vec, meta, fusion_vec=fusion)
    return {"ok": True, "dim": svc.store.dim, "product_id": req.product_id, "image_found": image_found, "image_note": None if image_found else desc}


@router.post("/vectors/upsert", response_model=VectorUpsertResponse)
def vectors_upsert(req: VectorUpsertRequest, svc: Services = Depends(get_services)):
    res = upsert_product(svc, req)
    return VectorUpsertResponse(ok=True, dim=res["dim"], product_id=req.product_id, image_found=res["image_found"])


@router.delete("/vectors/{product_id}")
def vectors_delete(product_id: int, svc: Services = Depends(get_services)):
    ok = svc.store.delete(product_id)
    return {"ok": True, "deleted": bool(ok)}


@router.get("/vectors/count")
def vectors_count(svc: Services = Depends(get_services)):
    return {"count": svc.store.count(), "stats": svc.store.stats()}


@router.post("/vectors/patch-meta/{product_id}")
def vectors_patch_meta(product_id: int, body: dict[str, Any], svc: Services = Depends(get_services)):
    ok = svc.store.update_meta(product_id, body)
    if not ok:
        raise HTTPException(status_code=404, detail="vector not found")
    return {"ok": True}
