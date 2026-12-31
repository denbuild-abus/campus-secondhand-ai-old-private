"""站内消息/咨询：围绕商品的买卖双方对话。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session

from ..common import FORBIDDEN, NOT_FOUND, PARAM_ERROR, UNAUTHORIZED, ApiError
from ..deps import current_user, get_db
from ..models import Message, Product, User, UserBehavior
from ..serializers import message_to_dict

router = APIRouter(prefix="/api/messages", tags=["消息"])


class MessageIn(BaseModel):
    productId: int
    receiverId: int
    content: str = Field(min_length=1, max_length=1000)
    parentId: int | None = None


def _nicknames(db: Session, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    return {u.id: (u.nickname or u.username) for u in db.query(User).filter(User.id.in_(ids)).all()}


@router.post("", summary="发送消息")
def send_message(body: MessageIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    content = (body.content or "").strip()
    if not content:
        raise ApiError(PARAM_ERROR, "消息内容不能为空")
    p = db.get(Product, body.productId)
    if p is None or p.status == "DELETED":
        raise ApiError(NOT_FOUND, "商品不存在")
    if p.status != "ON_SALE":
        raise ApiError(PARAM_ERROR, "商品已下架或已售出，无法发送咨询")
    if body.receiverId == user.id:
        raise ApiError(PARAM_ERROR, "不能给自己发送消息")
    receiver = db.get(User, body.receiverId)
    if receiver is None or receiver.status != 1:
        raise ApiError(NOT_FOUND, "接收方不存在")
    # 咨询必须与商品相关：接收方必须是卖家；若是卖家回复，则接收方必须是咨询过该商品的买家
    if p.seller_id == user.id:
        if body.receiverId == p.seller_id:
            raise ApiError(PARAM_ERROR, "不能给自己发送消息")
        talked = (
            db.query(Message.id)
            .filter(Message.product_id == p.id, Message.sender_id == body.receiverId, Message.receiver_id == user.id)
            .first()
        )
        if talked is None:
            raise ApiError(FORBIDDEN, "对方尚未咨询该商品，无法回复")
    elif receiver.id != p.seller_id:
        raise ApiError(FORBIDDEN, "只能向商品卖家发送咨询")
    parent = None
    if body.parentId:
        parent = db.get(Message, body.parentId)
        if parent is None or parent.product_id != p.id:
            raise ApiError(PARAM_ERROR, "回复的消息不存在")
    m = Message(product_id=p.id, sender_id=user.id, receiver_id=body.receiverId, content=content, parent_id=parent.id if parent else None, is_read=False)
    db.add(m)
    p.message_count = int(p.message_count or 0) + 1
    db.flush()
    db.add(UserBehavior(user_id=user.id, product_id=p.id, event_type="MESSAGE", category_id=p.category_id))
    names = _nicknames(db, {m.sender_id, m.receiver_id})
    reply = _nicknames(db, {parent.sender_id}) if parent else {}
    db.flush()
    return message_to_dict(m, names, reply)


@router.post("/read", summary="标记会话已读")
def mark_read(body: dict[str, Any], db: Session = Depends(get_db), user: User = Depends(current_user)):
    """body: {productId, peerId} —— 把对方发给我的该商品会话消息标记已读。返回本次标记数量。"""
    try:
        product_id = int(body.get("productId"))
        peer_id = int(body.get("peerId"))
    except (TypeError, ValueError):
        raise ApiError(PARAM_ERROR, "参数错误")
    n = (
        db.query(Message)
        .filter(
            Message.product_id == product_id,
            Message.sender_id == peer_id,
            Message.receiver_id == user.id,
            Message.is_read.is_(False),
        )
        .update({Message.is_read: True}, synchronize_session=False)
    )
    return {"marked": int(n or 0)}


@router.get("/unread-count", summary="未读消息数")
def unread_count(db: Session = Depends(get_db), user: User = Depends(current_user)):
    total = db.query(func.count(Message.id)).filter(Message.receiver_id == user.id, Message.is_read.is_(False)).scalar() or 0
    # 按会话分组统计（未读数 + 最后一条消息），供角标与会话列表使用
    rows = (
        db.query(Message)
        .filter(Message.receiver_id == user.id, Message.is_read.is_(False))
        .order_by(desc(Message.created_at), desc(Message.id))
        .all()
    )
    conv: dict[tuple[int, int], int] = {}
    for m in rows:
        key = (m.product_id, m.sender_id)
        conv[key] = conv.get(key, 0) + 1
    return {"total": int(total), "conversations": [{"productId": k[0], "peerId": k[1], "count": v} for k, v in conv.items()]}


@router.get("/conversations", summary="会话列表")
def conversations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """以 (商品, 对方用户) 为会话维度，返回每个会话的最后一条消息与未读数。"""
    msgs = (
        db.query(Message)
        .filter(or_(Message.sender_id == user.id, Message.receiver_id == user.id))
        .order_by(desc(Message.created_at), desc(Message.id))
        .all()
    )
    groups: dict[tuple[int, int], dict[str, Any]] = {}
    for m in msgs:
        peer = m.sender_id if m.receiver_id == user.id else m.receiver_id
        key = (m.product_id, peer)
        g = groups.get(key)
        if g is None:
            g = {"productId": m.product_id, "peerId": peer, "unreadCount": 0, "lastMessage": m}
            groups[key] = g
        else:
            # 非最后一条：统计未读
            pass
        if m.receiver_id == user.id and not m.is_read:
            g["unreadCount"] += 1
    product_ids = {k[0] for k in groups}
    peer_ids = {k[1] for k in groups}
    names = _nicknames(db, peer_ids)
    products = {p.id: p for p in db.query(Product).filter(Product.id.in_(product_ids)).all()} if product_ids else {}
    # 最后发言者的回复对象昵称
    all_names_ids = set(names.keys()) | {user.id}
    for g in groups.values():
        lm: Message = g["lastMessage"]
        g["_msg"] = lm
    convs = []
    for (pid, peer), g in groups.items():
        lm: Message = g["_msg"]
        p = products.get(pid)
        last = message_to_dict(lm, {**names, user.id: user.nickname or user.username})
        convs.append(
            {
                "productId": pid,
                "peerId": peer,
                "peerNickname": names.get(peer, "用户"),
                "productTitle": p.title if p else "（商品已删除）",
                "productCover": p.cover_image_url if p else "",
                "productStatus": p.status if p else "DELETED",
                "productPrice": float(p.price) if p else None,
                "lastMessage": last,
                "lastMessageAt": last["createdAt"],
                "unreadCount": g["unreadCount"],
            }
        )
    convs.sort(key=lambda c: c["lastMessage"]["id"], reverse=True)
    return {"items": convs, "total": len(convs)}


@router.get("", summary="会话消息列表（?productId=&peerId=）")
def list_messages(
    productId: int = Query(...),
    peerId: int = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    p = db.get(Product, productId)
    if p is None:
        raise ApiError(NOT_FOUND, "商品不存在")
    cond = or_(
        and_(Message.sender_id == user.id, Message.receiver_id == peerId),
        and_(Message.sender_id == peerId, Message.receiver_id == user.id),
    )
    rows = (
        db.query(Message)
        .filter(Message.product_id == productId)
        .filter(cond)
        .order_by(Message.created_at.asc(), Message.id.asc())
        .all()
    )
    names = _nicknames(db, {user.id, peerId})
    result = [message_to_dict(m, names, names) for m in rows]
    # 返回附带商品摘要，方便聊天页展示
    return {
        "items": result,
        "total": len(result),
        "product": {
            "id": p.id,
            "title": p.title,
            "coverImageUrl": p.cover_image_url or "",
            "price": float(p.price),
            "status": p.status,
            "sellerId": p.seller_id,
        },
        "peer": {"id": peerId, "nickname": names.get(peerId, "用户")},
    }
