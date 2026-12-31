"""数据库连接与会话。"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    """统一的 UTC 朴素时间（与 SQLite / 各数据库兼容）。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_engine(database_url: str):
    if database_url.startswith("sqlite"):
        # 确保目录存在
        path_part = database_url.split("sqlite:///", 1)[-1]
        if path_part and path_part != ":memory:" and not path_part.startswith("file:"):
            Path(path_part).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        connect_args = {"check_same_thread": False}
        if ":memory:" in database_url:
            from sqlalchemy.pool import StaticPool

            return create_engine(database_url, connect_args=connect_args, poolclass=StaticPool)
        return create_engine(database_url, connect_args=connect_args)
    return create_engine(database_url, pool_pre_ping=True)


def make_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
