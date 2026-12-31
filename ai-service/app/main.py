"""二手闲置交易系统 —— Python 智能服务入口（仅对内暴露 /internal/*）。

启动：uvicorn app.main:app --host 127.0.0.1 --port 8000
默认 CLIP_MOCK_MODE=true（离线确定性特征）；配置 VLM_API_KEY 后自动启用真实多模态文案生成。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .dependencies import Services
from .routers import api_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("ai-service")


def create_app(settings=None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="SecondHand AI Service", version="1.0.0", docs_url="/internal/docs", openapi_url="/internal/openapi.json")
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"],
    )
    app.state.services = Services(settings)
    app.include_router(api_router)

    @app.get("/internal/health")
    def health():
        svc: Services = app.state.services
        s = svc.settings
        return {
            "status": "up",
            "clipModel": s.clip_model_name if svc.encoder.mode == "clip" else "mock-feature-encoder",
            "clipMockMode": svc.encoder.mode == "mock",
            "vectorCount": svc.store.count(),
            "vlmConfigured": svc.vlm.configured,
            "vectorBackend": svc.store.stats()["backend"],
            "dim": svc.store.dim,
        }

    @app.on_event("startup")
    def _startup():
        svc: Services = app.state.services
        log.info("ai-service started: clip_mode=%s vectors=%d faiss=%s", svc.encoder.mode, svc.store.count(), svc.store.stats()["backend"])

    return app


app = create_app()
