"""业务后端配置：全部可通过环境变量 / .env 覆盖。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "secondhand-backend"
    host: str = "127.0.0.1"
    port: int = 8080
    # 默认使用本地 SQLite（backend/data/secondhand.db），也可通过 DATABASE_URL 指向 MySQL 等数据库
    database_url: str = "sqlite:///" + (BACKEND_DIR / "data" / "secondhand.db").as_posix()
    uploads_dir: str = str(BACKEND_DIR / "uploads")
    jwt_secret: str = "secondhand-demo-dev-secret-change-me-in-prod"
    jwt_expire_hours: int = 168
    # ---------- 智能服务 ----------
    ai_enabled: bool = True
    ai_base_url: str = "http://127.0.0.1:8000"
    ai_search_timeout: float = 5.0
    ai_image_timeout: float = 8.0
    ai_recommend_timeout: float = 2.5
    ai_copy_timeout: float = 55.0
    ai_vector_timeout: float = 5.0
    vector_sync_interval: float = 15.0
    # ---------- 数据 ----------
    seed_demo_data: bool = True
    cors_origins: str = "*"


@lru_cache
def get_settings() -> Settings:
    return Settings()
