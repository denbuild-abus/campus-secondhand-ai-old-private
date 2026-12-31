"""智能服务（FastAPI ai-service）HTTP 客户端：统一超时、异常转换为 None 以便降级。"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from .config import Settings
from .models import Product

log = logging.getLogger("backend.ai")


class AiClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self.base_url = (settings.ai_base_url or "").rstrip("/")

    @property
    def enabled(self) -> bool:
        return bool(self.s.ai_enabled and self.base_url)

    # ------------------------------------------------------------------ core
    def _request(
        self,
        method: str,
        path: str,
        timeout: float,
        *,
        json_body: Any = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> Any | None:
        if not self.enabled:
            return None
        url = self.base_url + path
        try:
            with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(1.5, timeout))) as client:
                resp = client.request(method, url, json=json_body, data=data, files=files)
            if resp.status_code >= 400:
                log.warning("ai-service %s %s -> HTTP %s: %s", method, path, resp.status_code, resp.text[:300])
                return None
            return resp.json()
        except Exception as e:  # noqa: BLE001 —— 任何失败都走降级
            log.warning("ai-service %s %s unavailable: %s: %s", method, path, type(e).__name__, str(e)[:160])
            return None

    # ------------------------------------------------------------------ api
    def health(self) -> dict[str, Any] | None:
        return self._request("GET", "/internal/health", timeout=2.0)

    def upsert_vector(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        return self._request("POST", "/internal/vectors/upsert", self.s.ai_vector_timeout, json_body=payload)

    def delete_vector(self, product_id: int) -> dict[str, Any] | None:
        return self._request("DELETE", f"/internal/vectors/{int(product_id)}", self.s.ai_vector_timeout)

    def patch_vector_meta(self, product_id: int, meta: dict[str, Any]) -> dict[str, Any] | None:
        return self._request("POST", f"/internal/vectors/patch-meta/{int(product_id)}", self.s.ai_vector_timeout, json_body=meta)

    def search_text(self, query: str, top_k: int, filters: dict[str, Any] | None) -> dict[str, Any] | None:
        body = {"query": query, "top_k": top_k, "filters": filters or None}
        res = self._request("POST", "/internal/search/text", self.s.ai_search_timeout, json_body=body)
        if not isinstance(res, dict) or not isinstance(res.get("items"), list):
            return None
        return res

    def search_image(
        self, file_bytes: bytes, filename: str, content_type: str, top_k: int, filters: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        import json

        form: dict[str, Any] = {"top_k": str(int(top_k))}
        if filters:
            form["filters"] = json.dumps(filters, ensure_ascii=False)
        files = {"file": (filename or "query.jpg", file_bytes, content_type or "image/jpeg")}
        res = self._request("POST", "/internal/search/image", self.s.ai_image_timeout, data=form, files=files)
        if not isinstance(res, dict) or not isinstance(res.get("items"), list):
            return None
        return res

    def generate_copy(
        self,
        *,
        image_bytes: bytes | None = None,
        filename: str = "image.jpg",
        content_type: str = "image/jpeg",
        image_url: str | None = None,
        style: str = "简洁",
        hint: str = "",
        category_hint: str | None = None,
        condition_hint: str | None = None,
    ) -> dict[str, Any] | None:
        form: dict[str, Any] = {"style": style or "简洁", "hint": hint or ""}
        if image_url:
            form["imageUrl"] = image_url
        if category_hint:
            form["categoryHint"] = category_hint
        if condition_hint:
            form["conditionHint"] = condition_hint
        files: dict[str, Any] | None = None
        if image_bytes is not None:
            files = {"file": (filename or "image.jpg", image_bytes, content_type or "image/jpeg")}
        res = self._request("POST", "/internal/ai/generate-copy", self.s.ai_copy_timeout, data=form, files=files)
        if not isinstance(res, dict) or "title" not in res:
            return None
        return res

    def recommend(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        res = self._request("POST", "/internal/recommendations", self.s.ai_recommend_timeout, json_body=payload)
        if not isinstance(res, dict) or not isinstance(res.get("items"), list):
            return None
        return res


def vector_payload(p: Product) -> dict[str, Any]:
    return {
        "product_id": p.id,
        "image_path_or_url": p.cover_image_url or "",
        "title": p.title or "",
        "description": p.description or "",
        "category_id": p.category_id,
        "category_name": p.category.name if p.category is not None else "",
        "price": float(p.price or 0),
        "condition_level": p.condition_level,
        "status": p.status,
    }


def safe_vector_upsert(client: AiClient, p: Product) -> bool:
    """把商品写入向量库；成功返回 True。"""
    if not client.enabled:
        return False
    res = client.upsert_vector(vector_payload(p))
    return bool(res and res.get("ok"))
