"""智能服务不可用时的本地降级逻辑：规则文案、热度推荐。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from .models import Product

CATEGORY_KEYWORDS: list[tuple[str, list[str]]] = [
    ("数码电子", ["iphone", "手机", "平板", "ipad", "耳机", "键盘", "鼠标", "相机", "电脑", "笔记本", "手表", "游戏机", "switch", "充电宝", "显示器", "音箱", "音响", "数码", "airpods", "华为", "小米", "索尼"]),
    ("图书教材", ["书", "教材", "真题", "考研", "英语", "四六级", "小说", "习题", "笔记"]),
    ("服饰鞋包", ["衣", "外套", "卫衣", "鞋", "包", "帽", "裤", "裙", "羽绒服", "围巾"]),
    ("生活家居", ["台灯", "灯", "水杯", "杯", "收纳", "床", "枕", "被", "厨", "锅", "摆件", "香薰", "蜡烛", "家居"]),
    ("运动户外", ["自行车", "单车", "骑行", "瑜伽", "哑铃", "羽毛球", "球拍", "篮球", "足球", "帐篷", "露营", "跑鞋", "运动"]),
    ("美妆个护", ["口红", "唇膏", "粉底", "面膜", "香水", "护肤", "防晒", "眼影", "化妆", "洁面", "精华", "洗护"]),
    ("乐器文玩", ["吉他", "尤克里里", "钢琴", "电子琴", "口琴", "笛子", "手串", "文玩", "茶具", "乐器"]),
]


def infer_category(text: str) -> str:
    t = (text or "").lower()
    for name, kws in CATEGORY_KEYWORDS:
        for k in kws:
            if k in t:
                return name
    return "其他闲置"


def infer_condition(text: str) -> str:
    t = text or ""
    for c in ["全新", "99新", "95新", "9成新", "8成新及以下"]:
        if c in t:
            return c
    return "9成新"


def fallback_copy(
    *, style: str = "简洁", hint: str = "", category_hint: str | None = None, condition_hint: str | None = None
) -> dict[str, Any]:
    """与 ai-service 规则文案同风格的本地兜底（智能服务完全不可用时）。"""
    hint = (hint or "").strip()
    category = category_hint or infer_category(hint)
    condition = condition_hint or infer_condition(hint)
    keyword = (hint or "个人闲置好物")[:14]
    short = keyword if len(keyword) <= 10 else keyword[:10]
    if style == "种草":
        title = f"自用宝藏 {short}｜{condition}诚意转让 手慢无"
        description = (
            f"来自个人的{short}，成色{condition}，日常使用很爱惜。{category}类好物，功能完好，细节可私聊看图。"
            f"闲置在家占地方，想转给真正需要它的有缘人。价格实在，支持站内留言咨询，看好再拍～"
        )
    elif style == "成色详述":
        title = f"{short} {condition} 个人自用闲置 功能完好"
        description = (
            f"【商品】{short}（{category}）\n【成色】{condition}，外观如图，正常使用痕迹，无拆无修。\n"
            f"【功能】各项功能测试正常，可当面验货。\n【说明】个人闲置转让，非商家，介意成色细节请先留言确认，谢谢理解。"
        )
    else:
        title = f"{short} {condition} 个人闲置 低价转"
        description = (
            f"个人闲置{short}，成色{condition}，功能正常，配件情况以图片为准。"
            f"适合日常自用或入门体验，价格可小刀，同城可自提。有需要的朋友欢迎站内留言～"
        )
    title = title[:30]
    return {
        "title": title,
        "description": description,
        "suggestedCategory": category,
        "suggestedCondition": condition if condition in {"全新", "99新", "95新", "9成新", "8成新及以下"} else "9成新",
        "degraded": True,
        "rawModel": {"mode": "backend-rule-fallback"},
    }


def _heat(p: Product) -> float:
    return (p.view_count or 0) + 3.0 * (p.favorite_count or 0) + 4.0 * (p.message_count or 0)


def fallback_recommend(
    db: Session,
    *,
    scene: str,
    user_id: int | None,
    product_id: int | None,
    category_id: int | None,
    keyword: str | None,
    exclude_ids: set[int],
    limit: int,
) -> dict[str, Any]:
    """智能服务超时/不可用时的降级推荐：同分类或热门/最新在售商品。"""
    request_id = "fb" + uuid.uuid4().hex[:14]
    q = db.query(Product).filter(Product.status == "ON_SALE")
    if user_id:
        q = q.filter(Product.seller_id != user_id)
    if exclude_ids:
        q = q.filter(~Product.id.in_(exclude_ids))
    rows: list[Product] = q.order_by(desc(Product.created_at)).limit(500).all()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    cur_prod = next((r for r in rows if r.id == product_id), None) if product_id else None
    target_cat = category_id or (cur_prod.category_id if cur_prod else None)
    kw = (keyword or "").strip().lower()

    def score(p: Product) -> tuple[float, str, str]:
        heat = _heat(p)
        age_days = max((now - p.created_at).total_seconds() / 86400.0, 0.0) if p.created_at else 0.0
        fresh = 0.5 ** (age_days / 10.0)
        base = 0.12 * min(heat / 30.0, 1.0) + 0.08 * fresh
        if scene in ("detail", "category") and target_cat and p.category_id == target_cat:
            return (base + 0.14, "同分类热门", "category")
        if scene == "search" and kw and (kw in (p.title or "").lower() or kw in (p.description or "").lower()):
            return (base + 0.38, "相似商品", "vector")
        if kw and scene == "home" and (kw in (p.title or "").lower() or kw in (p.description or "").lower()):
            return (base + 0.2, "相似商品", "vector")
        return (base, "热门推荐" if heat > 0 else "最新发布", "hot" if heat > 0 else "latest")

    scored = [(p, *score(p)) for p in rows]
    scored.sort(key=lambda x: (-x[1], -(x[0].id or 0)))
    chosen: list[tuple[Product, float, str, str]] = []
    seller_cnt: dict[int, int] = {}
    for p, sc, reason, source in scored:
        if len(chosen) >= limit:
            break
        if seller_cnt.get(p.seller_id, 0) >= 2:
            continue
        seller_cnt[p.seller_id] = seller_cnt.get(p.seller_id, 0) + 1
        chosen.append((p, sc, reason, source))
    items = []
    for p, sc, reason, source in chosen:
        items.append({"product_id": p.id, "score": round(float(sc), 6), "reason": reason, "source": source, "_p": p})
    return {"request_id": request_id, "items": items, "degraded": True, "cold_start": True}
