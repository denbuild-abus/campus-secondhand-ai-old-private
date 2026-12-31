"""认证：注册 / 登录 / 当前用户 / 修改资料 / 修改密码 / 上传头像。"""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..common import PARAM_ERROR, UNAUTHORIZED, ApiError
from ..deps import current_user, get_db
from ..models import User
from ..security import create_token, hash_password, verify_password
from ..serializers import user_to_dict
from ..uploads import ImageStore

router = APIRouter(prefix="/api/auth", tags=["认证"])

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=6, max_length=32)
    nickname: str | None = Field(default=None, max_length=20)


class LoginIn(BaseModel):
    username: str
    password: str


class ProfileIn(BaseModel):
    nickname: str | None = Field(default=None, max_length=20)
    avatarUrl: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=20)


class PasswordIn(BaseModel):
    oldPassword: str
    newPassword: str = Field(min_length=6, max_length=32)


@router.post("/register", summary="注册")
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if not USERNAME_RE.match(body.username):
        raise ApiError(PARAM_ERROR, "用户名需为 3-20 位字母、数字或下划线")
    exists = db.query(User).filter(func.lower(User.username) == body.username.lower()).first()
    if exists:
        raise ApiError(PARAM_ERROR, "用户名已存在")
    nickname = (body.nickname or "").strip() or body.username
    if len(nickname) > 20:
        raise ApiError(PARAM_ERROR, "昵称不能超过 20 个字符")
    user = User(username=body.username, password_hash=hash_password(body.password), nickname=nickname, role="USER", status=1)
    db.add(user)
    db.flush()
    token = create_token(user.id, user.username, request.app.state.settings)
    return {"token": token, "user": user_to_dict(user)}


@router.post("/login", summary="登录")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.username) == (body.username or "").strip().lower()).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise ApiError(UNAUTHORIZED, "用户名或密码错误")
    if user.status != 1:
        raise ApiError(UNAUTHORIZED, "账号已被禁用，请联系管理员")
    token = create_token(user.id, user.username, request.app.state.settings)
    return {"token": token, "user": user_to_dict(user)}


@router.get("/me", summary="当前登录用户")
def me(user: User = Depends(current_user)):
    return user_to_dict(user)


@router.put("/profile", summary="修改个人资料")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.nickname is not None:
        nickname = body.nickname.strip()
        if not nickname:
            raise ApiError(PARAM_ERROR, "昵称不能为空")
        user.nickname = nickname
    if body.avatarUrl is not None:
        user.avatar_url = body.avatarUrl.strip()
    if body.phone is not None:
        user.phone = body.phone.strip()
    db.flush()
    return user_to_dict(user)


@router.put("/password", summary="修改密码")
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.oldPassword, user.password_hash):
        raise ApiError(PARAM_ERROR, "原密码不正确")
    if body.oldPassword == body.newPassword:
        raise ApiError(PARAM_ERROR, "新密码不能与原密码相同")
    user.password_hash = hash_password(body.newPassword)
    db.flush()
    return {"updated": True}


@router.post("/avatar", summary="上传头像")
async def upload_avatar(request: Request, file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    store: ImageStore = request.app.state.image_store
    url, _ = await store.save(file, kind="avatars", max_size=5 * 1024 * 1024)
    user.avatar_url = url
    db.flush()
    return {"avatarUrl": url}
