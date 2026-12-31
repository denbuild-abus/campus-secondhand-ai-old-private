"""智能推荐：多路召回（向量相似 / 用户兴趣 / 同分类 / 热门 / 最新）+ 可配置加权排序 + 过滤打散 + 推荐理由。

所有候选商品由业务后端传入（candidate_products），本模块只依赖向量库与候选元数据，无数据库耦合。
"""
from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any

import numpy as np

from ..config import Settings
from .clip_encoder import normalize

EVENT_WEIGHTS = {
    "MESSAGE": 4.0,
    "FAVORITE": 3.0,
    "CLICK": 1.0,
    "VIEW": 1.0,
    "SEARCH": 0.5,
}
NEGATIVE_EVENTS = {"UNFAVORITE"}

REASON_BY_SOURCE = {
    "vector": "相似商品",
    "interest": "根据你的浏览兴趣推荐",
    "category": "同分类热门",
    "hot": "热门推荐",
    "latest": "最新发布",
}


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    s = str(value or "").strip()
    if not s:
        return datetime.now(timezone.utc)
    s = s.replace("Z", "+00:00").replace(" ", "T")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class Recommender:
    def __init__(self, encoder, store, settings: Settings):
        self.encoder = encoder
        self.store = store
        self.s = settings

    # ------------------------------------------------------------ helpers
    def _candidate_vec(self, cand: dict[str, Any]) -> np.ndarray:
        pid = int(cand["id"])
        v = self.store.fusion_vector(pid)
        if v is not None:
            return v
        return self.encoder.encode_text(f"{cand.get('title', '')} {cand.get('category_name', '')} {cand.get('description', '')}")

    def _query_vector(self, scene: str, product_id, keyword: str | None, current: dict[str, Any] | None,
                      category_name: str | None) -> np.ndarray | None:
        if scene == "detail":
            if current is not None:
                v = self.store.fusion_vector(int(current["id"]))
                if v is not None:
                    return v
                return self.encoder.encode_text(f"{current.get('title', '')} {current.get('description', '')}")
            if product_id:
                v = self.store.fusion_vector(int(product_id))
                if v is not None:
                    return v
        if scene == "search":
            if keyword and keyword.strip():
                return self.encoder.encode_text(keyword.strip())
            if current is not None:
                return self._candidate_vec(current)
        if scene == "category":
            if keyword and keyword.strip():
                return self.encoder.encode_text(keyword.strip())
            if category_name:
                return self.encoder.encode_text(category_name)
        return None

    def _interest_vector(self, history: list[dict[str, Any]]) -> tuple[np.ndarray | None, set[int], list[int]]:
        """返回 (兴趣向量, 已交互商品 id 集合, 交互过的分类 id 列表按权重降序)。"""
        acc = np.zeros(self.store.dim, dtype=np.float32)
        interacted: set[int] = set()
        cat_affinity: dict[int, float] = {}
        for h in history[: self.s.rec_history_limit]:
            et = str(h.get("event_type", "")).upper()
            if et in NEGATIVE_EVENTS or et in ("EXPOSE", "PUBLISH"):
                continue
            pid = h.get("product_id")
            if pid in (None, ""):
                continue
            try:
                pid = int(pid)
            except (TypeError, ValueError):
                continue
            interacted.add(pid)
            base = EVENT_WEIGHTS.get(et, 0.0)
            if base <= 0:
                continue
            hours = float(h.get("hours_ago") or 0.0)
            days = max(hours, 0.0) / 24.0
            w = base * math.exp(-self.s.rec_decay_lambda * days)
            vec = self.store.fusion_vector(pid)
            if vec is not None:
                acc += w * vec
            meta = self.store.get(pid)
            if meta:
                cid = int(meta["meta"].get("category_id") or 0)
                if cid:
                    cat_affinity[cid] = cat_affinity.get(cid, 0.0) + w
        pref_cats = [c for c, _ in sorted(cat_affinity.items(), key=lambda x: -x[1])]
        if float(np.linalg.norm(acc)) < 1e-8:
            return None, interacted, pref_cats
        return normalize(acc), interacted, pref_cats

    def _preferred_price(self, history: list[dict[str, Any]]) -> float | None:
        prices: list[float] = []
        for h in history[: self.s.rec_history_limit]:
            if str(h.get("event_type", "")).upper() in ("EXPOSE", "PUBLISH"):
                continue
            pid = h.get("product_id")
            if pid in (None, ""):
                continue
            meta = self.store.get(pid)
            if meta:
                try:
                    prices.append(float(meta["meta"].get("price") or 0))
                except (TypeError, ValueError):
                    pass
        prices = [p for p in prices if p > 0]
        if not prices:
            return None
        return float(np.median(prices))

    # ------------------------------------------------------------ main
    def recommend(
        self,
        scene: str = "home",
        user_id: int | None = None,
        product_id: int | None = None,
        category_id: int | None = None,
        keyword: str | None = None,
        user_history: list[dict[str, Any]] | None = None,
        candidate_products: list[dict[str, Any]] | None = None,
        exclude_ids: list[int] | None = None,
        limit: int = 8,
        now: datetime | None = None,
        debug: bool = False,
    ) -> dict[str, Any]:
        s = self.s
        request_id = uuid.uuid4().hex[:16]
        now = now or datetime.now(timezone.utc)
        history = list(user_history or [])
        candidates = list(candidate_products or [])
        exclude = {int(x) for x in (exclude_ids or []) if str(x).strip() != ""}
        if product_id not in (None, ""):
            exclude.add(int(product_id))

        # 1) 硬性过滤：只在售、排除本人发布 / 当前浏览 / excludeProductIds
        filtered: list[dict[str, Any]] = []
        for c in candidates:
            try:
                cid_int = int(c["id"])
            except (KeyError, TypeError, ValueError):
                continue
            if str(c.get("status", "ON_SALE")) != "ON_SALE":
                continue
            if cid_int in exclude:
                continue
            if user_id not in (None, "", 0) and str(c.get("seller_id", "")) == str(user_id):
                continue
            filtered.append(c)

        if not filtered:
            return {"request_id": request_id, "items": [], "degraded": False, "cold_start": not history}

        # 2) 查询向量 / 用户兴趣向量
        current = None
        if product_id not in (None, ""):
            for c in candidates:
                if str(c.get("id")) == str(product_id):
                    current = c
                    break
        category_name = None
        if category_id not in (None, ""):
            for c in candidates:
                if str(c.get("category_id")) == str(category_id) and c.get("category_name"):
                    category_name = c.get("category_name")
                    break
        qvec = self._query_vector(scene, product_id, keyword, current, category_name)
        ivec, interacted, pref_cats = self._interest_vector(history)
        has_interest = ivec is not None
        preferred_price = self._preferred_price(history) if history else None

        # 3) 预计算候选向量与各打分分量
        ids = [int(c["id"]) for c in filtered]
        vecs = np.vstack([self._candidate_vec(c) for c in filtered])

        sim = np.clip(vecs @ qvec, 0.0, 1.0) if qvec is not None else np.zeros(len(filtered), dtype=np.float32)
        isim = np.clip(vecs @ ivec, 0.0, 1.0) if ivec is not None else np.zeros(len(filtered), dtype=np.float32)

        cat_scores = np.zeros(len(filtered), dtype=np.float32)
        prices = np.zeros(len(filtered), dtype=np.float32)
        fresh = np.zeros(len(filtered), dtype=np.float32)
        heat_raw = np.zeros(len(filtered), dtype=np.float32)
        cur_cat = int(category_id) if category_id not in (None, "") else (int(current.get("category_id") or 0) if current else 0)

        for i, c in enumerate(filtered):
            cid = int(c.get("category_id") or 0)
            if cur_cat and cid == cur_cat:
                cat_scores[i] = 1.0
            elif pref_cats and cid in pref_cats:
                # 用户偏好的分类按偏好权重给 0.4~0.7
                rank = pref_cats.index(cid)
                cat_scores[i] = max(0.35, 0.7 - 0.15 * rank)
            prices[i] = float(c.get("price") or 0)
            age_days = max((now - _parse_dt(c.get("created_at"))).total_seconds() / 86400.0, 0.0)
            fresh[i] = 2.0 ** (-age_days / max(s.rec_fresh_half_life_days, 1e-6))
            heat_raw[i] = (
                math.log1p(max(float(c.get("view_count") or 0), 0.0))
                + 3.0 * max(float(c.get("favorite_count") or 0), 0.0)
                + 4.0 * max(float(c.get("message_count") or 0), 0.0)
            )
        heat_max = float(heat_raw.max()) if len(heat_raw) else 0.0
        hot = (heat_raw / heat_max) if heat_max > 0 else np.zeros_like(heat_raw)

        if preferred_price:
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = np.abs(np.log(np.maximum(prices, 1e-6) / preferred_price))
            price_match = np.clip(1.0 - ratio / math.log(4.0), 0.0, 1.0).astype(np.float32)
        else:
            price_match = np.full(len(filtered), 0.5, dtype=np.float32)

        score = (
            s.rec_w_sim * sim
            + s.rec_w_cat * cat_scores
            + s.rec_w_price * price_match
            + s.rec_w_fresh * fresh
            + s.rec_w_hot * hot
            + s.rec_w_interest * isim
        ).astype(np.float32)

        # 4) 召回路由：记录每个候选来自哪几路召回（用于 source 与推荐理由）
        k_recall = max(int(s.rec_recall_size), 1)
        routes: dict[int, set[str]] = {pid: set() for pid in ids}

        def _take(scores: np.ndarray, source: str, mask: np.ndarray | None = None, min_score: float | None = None):
            order = np.argsort(-scores)
            taken = 0
            for idx in order:
                if taken >= k_recall:
                    break
                if mask is not None and not mask[idx]:
                    continue
                if min_score is not None and scores[idx] < min_score:
                    break
                routes[ids[int(idx)]].add(source)
                taken += 1

        if qvec is not None and float(sim.max()) > 1e-6:
            _take(sim, "vector")
        if has_interest and float(isim.max()) > 1e-6:
            _take(isim, "interest")
        if cur_cat:
            _take(cat_scores, "category", mask=cat_scores > 0)
        _take(hot, "hot", min_score=1e-9)
        _take(fresh, "latest")

        # 5) 近期已交互商品降权（非硬过滤）
        for i, pid in enumerate(ids):
            if pid in interacted:
                score[i] *= s.rec_repeat_penalty

        # 6) 排序 + 多样性打散（同一卖家最多 2 件，同一分类最多 5 件）
        # 主排序 score desc，且各路由优先保证首条来自主召回源
        order = np.argsort(-score)
        chosen: list[int] = []
        seller_cnt: dict[str, int] = {}
        cat_cnt: dict[int, int] = {}
        primary_source_by_scene = {"detail": "vector", "search": "vector", "home": "interest", "category": "category"}

        def pick(i: int) -> None:
            c = filtered[i]
            chosen.append(i)
            seller_cnt[str(c.get("seller_id"))] = seller_cnt.get(str(c.get("seller_id")), 0) + 1
            cc = int(c.get("category_id") or 0)
            cat_cnt[cc] = cat_cnt.get(cc, 0) + 1

        # 先尝试把主召回源的最高分候选置于首位
        if len(order) > 0:
            wanted = primary_source_by_scene.get(scene)
            if wanted:
                for idx in order:
                    if wanted in routes[ids[int(idx)]]:
                        pick(int(idx))
                        break
        for idx in order:
            if len(chosen) >= limit:
                break
            i = int(idx)
            if i in chosen:
                continue
            c = filtered[i]
            sk = str(c.get("seller_id"))
            cc = int(c.get("category_id") or 0)
            if seller_cnt.get(sk, 0) >= s.rec_max_per_seller:
                continue
            if cat_cnt.get(cc, 0) >= s.rec_max_per_category:
                continue
            pick(i)

        # 7) 组装结果与推荐理由
        cold_start = (not has_interest) and qvec is None
        items: list[dict[str, Any]] = []
        for i in chosen:
            c = filtered[i]
            pid = ids[i]
            r = routes.get(pid, set())
            src = self._pick_source(scene, r, sim[i], isim[i], cat_scores[i], hot[i], cold_start)
            item: dict[str, Any] = {
                "product_id": pid,
                "score": round(float(score[i]), 6),
                "reason": REASON_BY_SOURCE[src],
                "source": src,
            }
            if debug:
                item["components"] = {
                    "sim": round(float(sim[i]), 4),
                    "category": round(float(cat_scores[i]), 4),
                    "price": round(float(price_match[i]), 4),
                    "fresh": round(float(fresh[i]), 4),
                    "hot": round(float(hot[i]), 4),
                    "interest": round(float(isim[i]), 4),
                }
            items.append(item)

        return {
            "request_id": request_id,
            "items": items,
            "degraded": False,
            "cold_start": bool(cold_start),
        }

    @staticmethod
    def _pick_source(scene: str, routes: set[str], sim: float, isim: float, cat: float, hot: float, cold: bool) -> str:
        if scene == "detail" and "vector" in routes:
            return "vector"
        if scene == "search" and "vector" in routes:
            return "vector"
        if not cold and "interest" in routes and isim > 0.05:
            return "interest"
        if scene == "category" and "category" in routes and cat > 0:
            return "category"
        if scene == "category":
            return "hot" if "hot" in routes else "latest"
        if "hot" in routes and hot > 0:
            return "hot"
        if "latest" in routes:
            return "latest"
        if "vector" in routes:
            return "vector"
        if "category" in routes:
            return "category"
        return "hot"
