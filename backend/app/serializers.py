"""ORM 对象 → 接口字典（camelCase）。"""
from __future__ import annotations

from typing import Any

from .common import iso
from .models import Category, Message, Product, User


def user_to_dict(u: User) -> dict[str, Any]:
    return {
        "id": u.id,
        "username": u.username,
        "nickname": u.nickname,
        "avatarUrl": u.avatar_url or "",
        "phone": u.phone or "",
        "role": u.role,
        "status": u.status,
        "createdAt": iso(u.created_at),
    }


def user_brief(u: User | None) -> dict[str, Any] | None:
    if u is None:
        return None
    return {"id": u.id, "username": u.username, "nickname": u.nickname, "avatarUrl": u.avatar_url or ""}


def category_to_dict(c: Category) -> dict[str, Any]:
    return {"id": c.id, "name": c.name, "sortOrder": c.sort_order}


def product_to_dict(p: Product, *, favorited: bool | None = None, with_seller: bool = True) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": p.id,
        "sellerId": p.seller_id,
        "categoryId": p.category_id,
        "categoryName": p.category.name if p.category is not None else "",
        "title": p.title,
        "description": p.description or "",
        "price": float(p.price),
        "conditionLevel": p.condition_level,
        "brand": p.brand or "",
        "coverImageUrl": p.cover_image_url or "",
        "imageUrls": p.get_image_urls(),
        "status": p.status,
        "viewCount": int(p.view_count or 0),
        "favoriteCount": int(p.favorite_count or 0),
        "messageCount": int(p.message_count or 0),
        "vectorSynced": bool(p.vector_synced),
        "createdAt": iso(p.created_at),
        "updatedAt": iso(p.updated_at),
    }
    if p.ai_generated_title is not None:
        d["aiGeneratedTitle"] = p.ai_generated_title
    if p.ai_generated_description is not None:
        d["aiGeneratedDescription"] = p.ai_generated_description
    if with_seller:
        d["seller"] = user_brief(p.seller)
    if favorited is not None:
        d["favorited"] = bool(favorited)
    return d


def message_to_dict(m: Message, nicknames: dict[int, str], reply_nicknames: dict[int, str] | None = None) -> dict[str, Any]:
    return {
        "id": m.id,
        "productId": m.product_id,
        "senderId": m.sender_id,
        "senderNickname": nicknames.get(m.sender_id, "用户"),
        "receiverId": m.receiver_id,
        "receiverNickname": nicknames.get(m.receiver_id, "用户"),
        "parentId": m.parent_id,
        "replyToNickname": (reply_nicknames or {}).get(m.parent_id) if m.parent_id else None,
        "content": m.content,
        "isRead": bool(m.is_read),
        "createdAt": iso(m.created_at),
    }
