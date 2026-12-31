"""智能推荐：/internal/recommendations。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import Services, get_services
from ..schemas import RecommendRequest, RecommendResponse

router = APIRouter()


@router.post("/recommendations", response_model=RecommendResponse)
def recommendations(req: RecommendRequest, svc: Services = Depends(get_services)):
    res = svc.recommender.recommend(
        scene=req.scene,
        user_id=req.user_id,
        product_id=req.product_id,
        category_id=req.category_id,
        keyword=req.keyword,
        user_history=[h.model_dump() for h in req.user_history],
        candidate_products=req.candidate_products,
        exclude_ids=req.exclude_ids,
        limit=max(1, min(req.limit, 50)),
        debug=req.debug,
    )
    return RecommendResponse(**res)
