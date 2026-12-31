"""Pydantic v2 请求/响应模型（内部接口）。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class VectorUpsertRequest(BaseModel):
    product_id: int
    image_path_or_url: str
    title: str = ""
    description: str = ""
    category_id: int | None = None
    category_name: str | None = None
    price: float | None = None
    condition_level: str | None = None
    status: str = "ON_SALE"
    extra: dict[str, Any] | None = None


class VectorUpsertResponse(BaseModel):
    ok: bool = True
    dim: int
    product_id: int
    image_found: bool = True


class SearchFilters(BaseModel):
    category_id: int | None = None
    min_price: float | None = None
    max_price: float | None = None
    condition_levels: list[str] | None = None


class TextSearchRequest(BaseModel):
    query: str
    top_k: int = 20
    filters: SearchFilters | None = None
    exclude_ids: list[int] | None = None


class SearchItem(BaseModel):
    product_id: int
    score: float


class SearchResponse(BaseModel):
    items: list[SearchItem]
    degraded: bool = False
    mode: str = "fusion"


class CopywriteResponse(BaseModel):
    title: str
    description: str
    suggested_category: str
    suggested_condition: str
    degraded: bool
    raw_model: dict[str, Any] | None = None


class HistoryItem(BaseModel):
    product_id: int | None = None
    event_type: str = "VIEW"
    hours_ago: float = 0.0


class RecommendRequest(BaseModel):
    scene: str = "home"
    user_id: int | None = None
    product_id: int | None = None
    category_id: int | None = None
    keyword: str | None = None
    user_history: list[HistoryItem] = Field(default_factory=list)
    candidate_products: list[dict[str, Any]] = Field(default_factory=list)
    exclude_ids: list[int] = Field(default_factory=list)
    limit: int = 8
    debug: bool = False


class RecommendItem(BaseModel):
    product_id: int
    score: float
    reason: str
    source: str
    components: dict[str, float] | None = None


class RecommendResponse(BaseModel):
    request_id: str
    items: list[RecommendItem]
    degraded: bool = False
    cold_start: bool = False
