"""智能服务配置：全部可通过环境变量 / .env 覆盖。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = SERVICE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(SERVICE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "secondhand-ai-service"
    # ---------- CLIP ----------
    clip_mock_mode: bool = True
    clip_model_name: str = "OFA-Sys/chinese-clip-vit-base-patch16"
    clip_device: str = "cpu"
    embedding_dim: int = 512
    fusion_image_weight: float = 0.65
    fusion_text_weight: float = 0.35
    storage_dir: str = str(SERVICE_DIR / "storage")
    uploads_dir: str = str(ROOT_DIR / "backend" / "uploads")
    # 目录级回退：如果直接把 ai-service 的 uploads_dir 指向后端本地存储，可直接读到图片

    # ---------- VLM 文案 ----------
    vlm_base_url: str = ""
    vlm_api_key: str = ""
    vlm_model: str = "qwen-vl-plus"
    vlm_timeout: float = 20.0
    vlm_retry: int = 1

    # ---------- 推荐 ----------
    rec_w_sim: float = 0.38
    rec_w_cat: float = 0.14
    rec_w_price: float = 0.08
    rec_w_fresh: float = 0.08
    rec_w_hot: float = 0.12
    rec_w_interest: float = 0.20
    rec_history_limit: int = 30
    rec_decay_lambda: float = 0.05      # 时间衰减系数 λ（按天）
    rec_repeat_penalty: float = 0.7     # 已交互商品降权系数
    rec_max_per_seller: int = 2         # 同一卖家累计最多出现件数
    rec_max_per_category: int = 5       # 同一分类最多出现件数（避免霸屏）
    rec_fresh_half_life_days: float = 10.0
    rec_recall_size: int = 20           # 每路召回 Top-N


@lru_cache
def get_settings() -> Settings:
    return Settings()
