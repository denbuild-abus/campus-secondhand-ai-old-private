"""ai-service 单元测试：向量库、CLIP Mock 编码、文案生成降级、推荐冷启动与过滤规则、内部接口。"""
from __future__ import annotations

import io
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

SERVICE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVICE_DIR))

from app.config import Settings  # noqa: E402
from app.dependencies import Services  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.clip_encoder import MockClipEncoder, normalize  # noqa: E402
from app.services.recommender import Recommender  # noqa: E402
from app.services.vector_store import VectorStore  # noqa: E402


# --------------------------------------------------------------------------- fixtures
@pytest.fixture()
def settings(tmp_path):
    return Settings(
        clip_mock_mode=True,
        storage_dir=str(tmp_path / "storage"),
        uploads_dir=str(tmp_path / "uploads"),
        vlm_api_key="",
        vlm_base_url="",
    )


@pytest.fixture()
def svc(settings):
    return Services(settings)


def make_image(color=(200, 60, 50), size=(128, 96), stripes=False) -> bytes:
    img = Image.new("RGB", size, (245, 245, 245))
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, size[0] - 16, size[1] - 16], fill=color)
    if stripes:
        for x in range(16, size[0] - 16, 8):
            d.line([(x, 16), (x, size[1] - 16)], fill=(250, 220, 60), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def seed_vectors(svc: Services):
    """写入若干商品向量并返回候选列表。"""
    now = datetime.now(timezone.utc)
    products = [
        (1, "iPhone 13 128G 国行 95新", "苹果手机 蓝色 无维修 电池健康 86%", 1, "数码电子", 3299.0, "95新", 3, 10, 5, 2, 2),
        (2, "华为 MatePad 平板电脑", "安卓平板 学习办公 网课 手写笔", 1, "数码电子", 1299.0, "9成新", 6, 40, 3, 1, 1),
        (3, "索尼降噪耳机 WH-1000XM4", "头戴式蓝牙耳机 主动降噪 通勤必备", 1, "数码电子", 1099.0, "95新", 30, 80, 1, 0, 0),
        (4, "考研英语一真题与单词书", "2025考研 英语 四级 六级 单词书 习题", 2, "图书教材", 25.0, "9成新", 9, 120, 1, 0, 0),
        (5, "骑行山地自行车 24速", "铝合金车架 骑行 山地车 22寸", 5, "运动户外", 480.0, "8成新及以下", 20, 150, 2, 2, 0),
        (6, "香奈儿口红 丝绒 58号", "大牌口红 唇膏 专柜 礼盒 生日礼物", 6, "美妆个护", 210.0, "99新", 15, 60, 1, 1, 0),
        (7, "尤克里里 23寸 桃花心", "吉他 乐器 入门 民谣 新手 送琴包", 7, "乐器文玩", 158.0, "9成新", 45, 45, 1, 0, 1),
        (8, "黑胡桃木 手工摆件 二手", "家居 摆件 香薰 蜡烛 礼品", 4, "生活家居", 68.0, "全新", 1, 20, 0, 0, 0),
    ]
    for (pid, title, desc, cat_id, cat, price, cond, days_ago, views, favs, msgs, seller) in products:
        color = [(40, 60, 200), (250, 200, 40), (30, 30, 30), (220, 60, 60), (30, 160, 90), (240, 120, 160), (180, 120, 60), (90, 60, 40)][pid - 1]
        img_vec = svc.encoder.encode_image_bytes(make_image(color, stripes=pid % 2 == 0))
        txt_vec = svc.encoder.encode_text(f"{title} {cat} {desc}")
        fusion = normalize(svc.settings.fusion_image_weight * img_vec + svc.settings.fusion_text_weight * txt_vec)
        meta = {
            "title": title, "description": desc, "category_id": cat_id, "category_name": cat,
            "price": price, "condition_level": cond, "status": "ON_SALE", "image_found": True,
        }
        svc.store.upsert(pid, img_vec, txt_vec, meta, fusion_vec=fusion)
    candidates = []
    for (pid, title, desc, cat_id, cat, price, cond, days_ago, views, favs, msgs, seller) in products:
        candidates.append({
            "id": pid, "seller_id": seller, "category_id": cat_id, "category_name": cat, "title": title,
            "description": desc, "price": price, "condition_level": cond, "status": "ON_SALE",
            "view_count": views, "favorite_count": favs, "message_count": msgs,
            "created_at": (now - timedelta(days=days_ago)).isoformat(),
        })
    return candidates, now


# --------------------------------------------------------------------------- 向量库
def test_vector_store_crud_and_persistence(tmp_path):
    dim = 8
    store = VectorStore(dim=dim, storage_dir=str(tmp_path / "vs"))
    a = normalize(np.array([1, 0, 0, 0, 0, 0, 0, 0], dtype=np.float32))
    b = normalize(np.array([0.9, 0.1, 0, 0, 0, 0, 0, 0], dtype=np.float32))
    c = normalize(np.array([0, 1, 0, 0, 0, 0, 0, 0], dtype=np.float32))
    store.upsert(1, a, a, {"status": "ON_SALE", "price": 10, "category_id": 1}, fusion_vec=a)
    store.upsert(2, b, b, {"status": "ON_SALE", "price": 20, "category_id": 1}, fusion_vec=b)
    store.upsert(3, c, c, {"status": "OFF_SHELF", "price": 5, "category_id": 2}, fusion_vec=c)
    res = store.search(a, top_k=10)
    assert [r["product_id"] for r in res] == [1, 2]  # 下架商品被过滤
    assert res[0]["score"] > res[1]["score"]
    # 过滤条件
    assert store.search(a, top_k=10, filters={"min_price": 15})[0]["product_id"] == 2
    assert store.search(a, top_k=10, filters={"category_id": 2}) == []
    # 更新 & 删除
    store.update_meta(2, {"status": "SOLD"})
    assert [r["product_id"] for r in store.search(a, top_k=10)] == [1]
    assert store.delete(1) is True
    assert store.count() == 2
    # 持久化重新加载
    again = VectorStore(dim=dim, storage_dir=str(tmp_path / "vs"))
    assert again.count() == 2
    assert again.get(2)["meta"]["status"] == "SOLD"


# --------------------------------------------------------------------------- 编码器
def test_mock_encoder_deterministic_and_normalized():
    enc = MockClipEncoder()
    v1 = enc.encode_text("iPhone 13 手机 95新")
    v2 = enc.encode_text("iPhone 13 手机 95新")
    assert v1.shape == (512,)
    assert np.allclose(v1, v2)
    assert abs(float(np.linalg.norm(v1)) - 1.0) < 1e-5
    # 语义相近文本相似度更高
    q = enc.encode_text("想要一台苹果手机")
    sim_phone = float(q @ enc.encode_text("iPhone 13 128G 国行 苹果手机 95新"))
    sim_book = float(q @ enc.encode_text("考研英语真题 图书教材 单词书"))
    assert sim_phone > sim_book
    # 图像编码稳定
    i1 = enc.encode_image_bytes(make_image((200, 60, 50)))
    i2 = enc.encode_image_bytes(make_image((200, 60, 50)))
    i3 = enc.encode_image_bytes(make_image((40, 60, 200)))
    assert abs(float(np.linalg.norm(i1)) - 1.0) < 1e-5
    assert float(i1 @ i2) > 0.99
    assert float(i1 @ i3) < float(i1 @ i2)


# --------------------------------------------------------------------------- 文案
def test_copywriter_fallback_when_no_key(settings):
    svc = Services(settings)
    assert svc.vlm.configured is False
    res = svc.vlm.generate(make_image((200, 60, 50)), style="简洁")
    assert res["degraded"] is True
    assert 10 <= len(res["title"]) <= 30
    assert len(res["description"]) > 30
    assert res["suggested_category"] in {"数码电子", "图书教材", "服饰鞋包", "生活家居", "运动户外", "美妆个护", "乐器文玩", "其他闲置"}
    # 关键词提示可推断分类
    res2 = svc.vlm.generate(make_image((200, 60, 50)), hint="iPhone 手机 自用")
    assert res2["suggested_category"] == "数码电子"
    assert res2["degraded"] is True


def test_copywriter_fallback_on_timeout(settings, monkeypatch):
    s = settings.model_copy(update={"vlm_api_key": "sk-fake", "vlm_base_url": "http://127.0.0.1:9/v1", "vlm_timeout": 0.5, "vlm_retry": 1})
    svc = Services(s)
    assert svc.vlm.configured is True
    res = svc.vlm.generate(make_image((30, 160, 90)), style="种草")
    assert res["degraded"] is True
    assert res["raw_model"] and "error" in res["raw_model"]


# --------------------------------------------------------------------------- 推荐
def _args(items):
    return {int(i["product_id"]) for i in items}


def test_recommend_cold_start_hot_and_latest(svc):
    candidates, now = seed_vectors(svc)
    res = svc.recommender.recommend(scene="home", candidate_products=candidates, limit=5, now=now)
    assert res["cold_start"] is True
    assert len(res["items"]) == 5
    assert len(_args(res["items"])) == 5  # 去重
    assert all(i["reason"] for i in res["items"])
    assert {i["source"] for i in res["items"]} <= {"hot", "latest", "category", "vector"}


def test_recommend_filters_own_offshelf_deleted_exclude_current(svc):
    candidates, now = seed_vectors(svc)
    candidates[2]["status"] = "OFF_SHELF"     # id 3 下架
    candidates[5]["status"] = "DELETED"       # id 6 已删除
    candidates[6]["status"] = "SOLD"          # id 7 已售
    res = svc.recommender.recommend(
        scene="home", user_id=2, product_id=8, exclude_ids=[4], candidate_products=candidates, limit=20, now=now,
    )
    ids = _args(res["items"])
    assert 3 not in ids and 6 not in ids and 7 not in ids      # 非在售
    assert 8 not in ids                                        # 当前浏览
    assert 4 not in ids                                        # exclude_ids
    assert all(c["seller_id"] != 2 for c in candidates if c["id"] in ids)  # 不推荐自己发布的
    # 在售且未被排除的为 {1,2,5}；但 id 1 的卖家正是 user_id=2（自己的商品不推荐给自己），所以只剩 {2,5}
    assert ids == {2, 5}


def test_recommend_detail_vector_similarity_first(svc):
    candidates, now = seed_vectors(svc)
    res = svc.recommender.recommend(scene="detail", product_id=1, candidate_products=candidates, limit=4, now=now)
    assert res["items"][0]["source"] == "vector"
    assert res["items"][0]["reason"] == "相似商品"
    assert 1 not in _args(res["items"])
    # 与 iPhone 最相似的应是数码电子类的平板/耳机
    top2 = _args(res["items"][:2])
    assert top2 & {2, 3}


def test_recommend_interest_and_repeat_penalty(svc):
    candidates, now = seed_vectors(svc)
    history = [
        {"product_id": 1, "event_type": "FAVORITE", "hours_ago": 2},
        {"product_id": 1, "event_type": "VIEW", "hours_ago": 5},
        {"product_id": 2, "event_type": "MESSAGE", "hours_ago": 10},
    ]
    res = svc.recommender.recommend(
        scene="home", user_id=9, user_history=history, candidate_products=candidates, limit=7, now=now, debug=True,
    )
    assert res["cold_start"] is False
    assert any(i["source"] == "interest" for i in res["items"])
    by_id = {i["product_id"]: i for i in res["items"]}
    # 已交互商品降权：把兴趣/价格/分类权重置 0 后，分数只由 sim/fresh/hot 与降权系数决定
    s2 = svc.settings.model_copy(update={"rec_w_interest": 0.0, "rec_w_price": 0.0, "rec_w_cat": 0.0})
    rec2 = type(svc.recommender)(svc.recommender.encoder, svc.recommender.store, s2)
    plain = {i["product_id"]: i["score"] for i in rec2.recommend(scene="home", candidate_products=candidates, limit=20, now=now)["items"]}
    pen = {i["product_id"]: i["score"] for i in rec2.recommend(
        scene="home", candidate_products=candidates, limit=20, now=now,
        user_history=[{"product_id": 1, "event_type": "VIEW", "hours_ago": 1}, {"product_id": 2, "event_type": "FAVORITE", "hours_ago": 2}],
    )["items"]}
    assert pen[1] == pytest.approx(plain[1] * s2.rec_repeat_penalty, rel=1e-3)
    assert pen[2] == pytest.approx(plain[2] * s2.rec_repeat_penalty, rel=1e-3)
    assert pen[5] == pytest.approx(plain[5], rel=1e-3)  # 未交互商品不打折（id 3 因同卖家打散未入选，改用 id 5）
    assert res["items"][0]["reason"] == "根据你的浏览兴趣推荐"


def test_recommend_diversity_max_per_seller(svc):
    candidates, now = seed_vectors(svc)
    # 让卖家 1 垄断：其余商品全部下架，只留卖家 1 的 3 件在售
    for c in candidates:
        if c["seller_id"] != 1:
            c["status"] = "OFF_SHELF"
    res = svc.recommender.recommend(scene="home", candidate_products=candidates, limit=10, now=now)
    sellers = [c["seller_id"] for c in candidates if c["id"] in _args(res["items"])]
    assert sellers.count(1) == svc.settings.rec_max_per_seller == 2
    assert len(res["items"]) == 2


def test_recommend_search_scene_vector_source(svc):
    candidates, now = seed_vectors(svc)
    res = svc.recommender.recommend(scene="search", keyword="降噪耳机", candidate_products=candidates, limit=4, now=now)
    assert res["items"][0]["source"] == "vector"
    assert 3 in _args(res["items"][:2])  # 索尼降噪耳机应排在向量相似前二


def test_recommend_category_scene(svc):
    candidates, now = seed_vectors(svc)
    res = svc.recommender.recommend(scene="category", category_id=1, candidate_products=candidates, limit=4, now=now)
    assert len(res["items"]) == 4
    got = [c["category_id"] for c in candidates if c["id"] in _args(res["items"])]
    # 当前分类先行，其余候选由热门/最新召回补足
    assert got[:3] == [1, 1, 1]
    assert got.count(1) == 3
    assert all(i["reason"] in {"同分类热门", "热门推荐", "最新发布", "相似商品"} for i in res["items"])


# --------------------------------------------------------------------------- HTTP 接口
def test_internal_http_endpoints(settings):
    app = create_app(settings)
    with TestClient(app) as client:
        h = client.get("/internal/health").json()
        assert h["status"] == "up" and h["clipMockMode"] is True and h["vlmConfigured"] is False
        r = client.post("/internal/vectors/upsert", json={
            "product_id": 101, "image_path_or_url": "", "title": "考研英语真题", "description": "英语一 单词书 四级",
            "category_id": 2, "category_name": "图书教材", "price": 25, "condition_level": "9成新", "status": "ON_SALE",
        }).json()
        assert r["ok"] is True and r["dim"] == 512
        r = client.post("/internal/vectors/upsert", json={
            "product_id": 102, "image_path_or_url": "", "title": "iPhone 苹果手机", "description": "国行 95新 电池健康",
            "category_id": 1, "category_name": "数码电子", "price": 3299, "condition_level": "95新", "status": "ON_SALE",
        }).json()
        assert r["ok"] is True
        items = client.post("/internal/search/text", json={"query": "苹果手机", "top_k": 5}).json()["items"]
        assert items[0]["product_id"] == 102
        # 以图搜索
        files = {"file": ("q.png", make_image((40, 60, 200)), "image/png")}
        items = client.post("/internal/search/image", files=files, data={"top_k": "5"}).json()["items"]
        assert len(items) == 2 and all("score" in i for i in items)
        # 文案
        files = {"file": ("q.png", make_image((40, 60, 200)), "image/png")}
        cw = client.post("/internal/ai/generate-copy", files=files, data={"style": "简洁", "hint": "iphone"}).json()
        assert cw["degraded"] is True and cw["suggested_category"] == "数码电子"
        # 推荐
        cands = [
            {"id": 101, "seller_id": 5, "category_id": 2, "category_name": "图书教材", "price": 25, "status": "ON_SALE", "created_at": "2026-12-20T00:00:00Z", "view_count": 3},
            {"id": 102, "seller_id": 6, "category_id": 1, "category_name": "数码电子", "price": 3299, "status": "ON_SALE", "created_at": "2026-12-25T00:00:00Z", "view_count": 8},
            {"id": 103, "seller_id": 6, "category_id": 1, "category_name": "数码电子", "price": 3299, "status": "SOLD", "created_at": "2026-12-25T00:00:00Z", "view_count": 8},
        ]
        rec = client.post("/internal/recommendations", json={"scene": "home", "user_id": 1, "candidate_products": cands, "limit": 5}).json()
        assert rec["request_id"]
        assert _args(rec["items"]) == {101, 102}
        # 删除
        assert client.delete("/internal/vectors/101").json()["ok"] is True
        assert client.get("/internal/health").json()["vectorCount"] == 1
