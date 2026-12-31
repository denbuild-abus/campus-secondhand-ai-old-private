"""FastAPI 依赖：数据库会话、鉴权、可选用户。"""
from __future__ import annotations

from typing import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .common import UNAUTHORIZED, ApiError
from .config import Settings
from .models import User
from .security import decode_token


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    factory = request.app.state.session_factory
    db: Session = factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    # 兼容 EventSource / 表单场景：query token（可选）
    t = request.query_params.get("token")
    return t or None


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = _extract_token(request)
    if not token:
        return None
    payload = decode_token(token, request.app.state.settings)
    if not payload:
        return None
    uid = payload.get("uid") or payload.get("sub")
    try:
        uid = int(uid)
    except (TypeError, ValueError):
        return None
    user = db.get(User, uid)
    if user is None or user.status != 1:
        return None
    return user


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    if not token:
        raise ApiError(UNAUTHORIZED, "未登录或登录已过期")
    payload = decode_token(token, request.app.state.settings)
    if not payload:
        raise ApiError(UNAUTHORIZED, "登录已过期，请重新登录")
    try:
        uid = int(payload.get("uid") or payload.get("sub"))
    except (TypeError, ValueError):
        raise ApiError(UNAUTHORIZED, "无效的登录凭证")
    user = db.get(User, uid)
    if user is None or user.status != 1:
        raise ApiError(UNAUTHORIZED, "用户不存在或已被禁用")
    return user
