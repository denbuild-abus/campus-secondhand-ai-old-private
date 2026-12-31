"""ORM 模型：6 张核心表（users, categories, products, favorites, messages, user_behaviors）。"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    nickname: Mapped[str] = mapped_column(String(50), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default="USER", nullable=False)
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ai_generated_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ai_generated_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    condition_level: Mapped[str] = mapped_column(String(20), nullable=False, default="9成新")
    brand: Mapped[str | None] = mapped_column(String(60), nullable=True)
    cover_image_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    image_urls: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON 数组文本
    status: Mapped[str] = mapped_column(String(20), default="ON_SALE", nullable=False, index=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    favorite_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    message_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    vector_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    seller = relationship("User", lazy="joined")
    category = relationship("Category", lazy="joined")

    __table_args__ = (
        Index("idx_category_status", "category_id", "status"),
        Index("idx_status_created", "status", "created_at"),
    )

    def get_image_urls(self) -> list[str]:
        try:
            arr = json.loads(self.image_urls or "[]")
            return [str(x) for x in arr] if isinstance(arr, list) else []
        except Exception:
            return []

    def set_image_urls(self, urls: list[str]) -> None:
        self.image_urls = json.dumps(urls, ensure_ascii=False)
        self.cover_image_url = urls[0] if urls else ""


class Favorite(Base):
    __tablename__ = "favorites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "product_id", name="uk_user_product"),)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    receiver_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    is_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    __table_args__ = (
        Index("idx_product_time", "product_id", "created_at"),
        Index("idx_receiver_read", "receiver_id", "is_read"),
    )


class UserBehavior(Base):
    __tablename__ = "user_behaviors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, default="anonymous", index=True)
    product_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_page: Mapped[str] = mapped_column(String(20), nullable=False, default="home")
    search_keyword: Mapped[str | None] = mapped_column(String(100), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_time: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    __table_args__ = (
        Index("idx_user_time", "user_id", "event_time"),
        Index("idx_session_time", "session_id", "event_time"),
        Index("idx_product_event", "product_id", "event_type"),
    )


EVENT_TYPES = {"EXPOSE", "CLICK", "VIEW", "SEARCH", "FAVORITE", "UNFAVORITE", "MESSAGE", "PUBLISH"}
PRODUCT_STATUSES = {"ON_SALE", "SOLD", "OFF_SHELF", "DELETED"}
CONDITION_LEVELS = ["全新", "99新", "95新", "9成新", "8成新及以下"]

__all__ = [
    "User", "Category", "Product", "Favorite", "Message", "UserBehavior",
    "EVENT_TYPES", "PRODUCT_STATUSES", "CONDITION_LEVELS",
]
