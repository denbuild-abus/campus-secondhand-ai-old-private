from fastapi import APIRouter

from . import copywrite, recommend, search, vectors

api_router = APIRouter(prefix="/internal")
api_router.include_router(vectors.router, tags=["vectors"])
api_router.include_router(search.router, tags=["search"])
api_router.include_router(copywrite.router, tags=["copywrite"])
api_router.include_router(recommend.router, tags=["recommend"])

__all__ = ["api_router"]
