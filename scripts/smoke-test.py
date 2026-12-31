"""主链路端到端冒烟测试（不污染业务数据：结束后删除本次发布的商品）。

覆盖：注册/登录 → 上传图片 → AI 生成文案 → 发布商品 → 文字/以图搜索 → 首页与详情页推荐
     → 收藏/取消收藏 → 留言与卖家回复 → 行为埋点 → 浏览历史 → 状态流转与删除。

运行（需先启动 ai-service:8000、backend:8080）：
    C:\\Users\\pc\\anaconda3\\python.exe scripts\\smoke-test.py
可选环境变量：API_BASE（默认 http://127.0.0.1:8080）
"""
from __future__ import annotations

import io
import os
import sys
import time
import uuid

import httpx
from PIL import Image, ImageDraw

API = os.environ.get("API_BASE", "http://127.0.0.1:8080").rstrip("/")
client = httpx.Client(timeout=90.0)
passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
        print(f"  [PASS] {name}" + (f" -> {detail}" if detail else ""))
    else:
        failed.append(name)
        print(f"  [FAIL] {name}" + (f" -> {detail}" if detail else ""))


def expect_ok(resp: httpx.Response, name: str):
    """断言统一响应 code==0 并返回 data。"""
    try:
        body = resp.json()
    except Exception:
        raise AssertionError(f"{name}: 非 JSON 响应 HTTP {resp.status_code}: {resp.text[:200]}")
    if body.get("code") != 0:
        raise AssertionError(f"{name}: code={body.get('code')} message={body.get('message')}")
    return body.get("data")


def make_test_image(color=(40, 90, 200)) -> bytes:
    img = Image.new("RGB", (480, 360), (245, 246, 250))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([50, 50, 430, 310], radius=24, fill=color)
    d.ellipse([110, 110, 230, 230], fill=(255, 255, 255))
    d.rectangle([260, 120, 400, 150], fill=(255, 255, 255))
    d.rectangle([260, 180, 370, 200], fill=(220, 230, 245))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    print(f"== 0. 服务健康检查 {API}")
    cats = expect_ok(client.get(f"{API}/api/categories"), "分类列表")
    check("GET /api/categories 返回 8 个分类", len(cats) == 8, f"count={len(cats)}")
    digital = next(c for c in cats if c["name"] == "数码电子")

    print("== 1. 注册 / 登录 / 当前用户")
    uname = "smoke_" + uuid.uuid4().hex[:8]
    data = expect_ok(client.post(f"{API}/api/auth/register", json={"username": uname, "password": "123456", "nickname": "冒烟测试用户"}), "注册")
    token = data["token"]
    check("注册返回 token 与用户信息", bool(token) and data["user"]["username"] == uname)
    data = expect_ok(client.post(f"{API}/api/auth/login", json={"username": uname, "password": "123456"}), "登录")
    token = data["token"]
    me = expect_ok(client.get(f"{API}/api/auth/me", headers=auth_header(token)), "当前用户")
    check("GET /api/auth/me 返回当前用户", me["username"] == uname and me["nickname"] == "冒烟测试用户")
    # 种子账号（验证 seed.sql 的 BCrypt 哈希可登录）
    seed_login = expect_ok(client.post(f"{API}/api/auth/login", json={"username": "student", "password": "123456"}), "种子账号登录")
    student_token = seed_login["token"]
    check("种子账号 student/123456 登录成功", seed_login["user"]["nickname"] == "校园卖家")
    # 未登录访问受限接口 → 40101
    r = client.get(f"{API}/api/auth/me")
    check("未登录访问受保护接口返回 40101", r.json().get("code") == 40101, str(r.json().get("message")))

    print("== 2. 上传图片 & 静态访问")
    png = make_test_image()
    data = expect_ok(client.post(f"{API}/api/files/upload", headers=auth_header(token), files={"file": ("smoke.png", png, "image/png")}), "上传图片")
    image_url = data["url"]
    check("上传返回 /uploads 图片地址", image_url.startswith("/uploads/images/") and image_url.endswith(".png"), image_url)
    img_resp = client.get(f"{API}{image_url}")
    check("上传后的图片可通过 /uploads 静态访问", img_resp.status_code == 200 and img_resp.headers.get("content-type", "").startswith("image/"))

    print("== 3. AI 一键生成标题与描述")
    data = expect_ok(client.post(f"{API}/api/ai/generate-copy", headers=auth_header(token),
                                 files={"file": ("smoke.png", png, "image/png")},
                                 data={"style": "种草", "hint": "iPhone 13 手机 95新"}), "AI 文案")
    check("返回标题/描述/建议分类/建议成色/degraded", all(k in data for k in ("title", "description", "suggestedCategory", "suggestedCondition", "degraded")),
          f"title={data['title']} degraded={data['degraded']}")
    ai_title, ai_desc = data["title"], data["description"]

    print("== 4. 发布商品 & 向量入库")
    payload = {
        "title": "冒烟测试 iPhone 13 128G 95新",
        "description": "端到端冒烟测试发布的商品，蓝色 iPhone 13 手机，功能正常。",
        "price": 2999.0, "categoryId": digital["id"], "conditionLevel": "95新", "brand": "Apple",
        "imageUrls": [image_url], "aiGeneratedTitle": ai_title, "aiGeneratedDescription": ai_desc,
    }
    prod = expect_ok(client.post(f"{API}/api/products", headers=auth_header(token), json=payload), "发布商品")
    pid = prod["id"]
    check("发布成功并自动回填卖家/分类", prod["id"] > 0 and prod["seller"]["username"] == uname and prod["categoryName"] == "数码电子")
    check("AI 原始文案与用户终稿分离保存", prod.get("aiGeneratedTitle") == ai_title and prod["title"] == payload["title"])
    # 向量同步状态（同步失败时后台 worker 15s 内补齐）
    synced = prod.get("vectorSynced", False)
    for _ in range(20):
        if synced:
            break
        time.sleep(1)
        cur = expect_ok(client.get(f"{API}/api/products/{pid}", headers=auth_header(token)), "商品详情")
        synced = cur.get("vectorSynced", False)
    check("新商品已写入向量库(vectorSynced=true)", synced)

    print("== 5. 商品列表 / 详情 / 筛选排序")
    page = expect_ok(client.get(f"{API}/api/products", params={"page": 1, "size": 5, "sort": "hot", "categoryId": digital["id"]}), "商品列表")
    check("列表分页字段 page/size/total/items 对齐前端", all(k in page for k in ("items", "total", "page", "size")) and len(page["items"]) <= 5,
          f"total={page['total']}")
    page2 = expect_ok(client.get(f"{API}/api/products", params={"keyword": "iPhone", "minPrice": 2000, "maxPrice": 4000, "conditionLevel": "95新", "sort": "price_asc"}), "关键词+价格+成色筛选")
    check("关键词/价格/成色筛选可用", any(i["id"] == pid for i in page2["items"]), f"hits={len(page2['items'])}")
    detail = expect_ok(client.get(f"{API}/api/products/{pid}", headers=auth_header(student_token)), "他人查看详情")
    check("他人查看详情返回 seller/favorited/isOwner=false", detail["isOwner"] is False and detail["favorited"] is False and detail["seller"]["username"] == uname)

    print("== 6. 跨模态检索（文字 / 以图）")
    res = expect_ok(client.get(f"{API}/api/search/text", params={"q": "iPhone 13 手机 95新", "topK": 10}), "文字搜商品")
    check("文字检索返回带 similarity 的商品", len(res["items"]) > 0 and res["items"][0].get("similarity") is not None and res["degraded"] is False,
          f"top1={res['items'][0]['title'] if res['items'] else '-'} sim={res['items'][0].get('similarity') if res['items'] else '-'}")
    check("文字检索结果包含刚发布的商品", any(i["id"] == pid for i in res["items"]))
    res_img = expect_ok(client.post(f"{API}/api/search/image", files={"file": ("query.png", png, "image/png")}, data={"topK": "10"}), "以图搜商品")
    check("以图搜图返回带 similarity 的商品", len(res_img["items"]) > 0 and res_img["degraded"] is False,
          f"hits={len(res_img['items'])} top1={res_img['items'][0]['title'] if res_img['items'] else '-'}")
    check("以图搜图命中刚发布的同图商品", any(i["id"] == pid for i in res_img["items"]))

    print("== 7. 智能推荐（首页 / 详情页 / 分类页）")
    sid = "smoke-" + uuid.uuid4().hex[:10]
    rec = expect_ok(client.get(f"{API}/api/recommendations", params={"scene": "home", "sessionId": sid, "size": 8}), "首页推荐")
    check("首页推荐返回 requestId/items，带 reason/source/product", bool(rec["requestId"]) and len(rec["items"]) > 0 and all(k in rec["items"][0] for k in ("product", "score", "reason", "source")),
          f"degraded={rec['degraded']} n={len(rec['items'])} reason0={rec['items'][0]['reason'] if rec['items'] else '-'}")
    check("推荐结果全部为在售商品", all(i["product"]["status"] == "ON_SALE" for i in rec["items"]))
    rec_d = expect_ok(client.get(f"{API}/api/recommendations", params={"scene": "detail", "productId": pid, "sessionId": sid, "size": 6}), "详情页相似推荐")
    check("详情页推荐不含当前商品本身", all(i["product"]["id"] != pid for i in rec_d["items"]), f"n={len(rec_d['items'])}")
    rec_c = expect_ok(client.get(f"{API}/api/recommendations", params={"scene": "category", "categoryId": digital["id"], "size": 6}), "分类页推荐")
    check("分类页推荐非空", len(rec_c["items"]) > 0)

    print("== 8. 收藏 / 取消收藏 / 我的收藏")
    fav = expect_ok(client.post(f"{API}/api/favorites/{pid}", headers=auth_header(student_token)), "收藏")
    check("收藏成功且计数 +1", fav["favorited"] is True and fav["favoriteCount"] >= 1, str(fav))
    favs = expect_ok(client.get(f"{API}/api/users/me/favorites", headers=auth_header(student_token)), "我的收藏")
    check("我的收藏包含该商品", any(p["id"] == pid for p in favs))
    fav = expect_ok(client.delete(f"{API}/api/favorites/{pid}", headers=auth_header(student_token)), "取消收藏")
    check("取消收藏成功", fav["favorited"] is False, str(fav))

    print("== 9. 站内留言 & 卖家回复 & 收到的留言")
    m1 = expect_ok(client.post(f"{API}/api/products/{pid}/messages", headers=auth_header(student_token), json={"content": "同学你好，这个还在吗？"}), "买家留言")
    check("买家留言成功，接收方为卖家", m1["senderNickname"] == "校园卖家" and m1["receiverNickname"] == "冒烟测试用户" and m1["parentId"] is None)
    # 用种子卖家 student 给种子买家 buyer 的留言做回复测试（商品 1）
    inbox_before = expect_ok(client.get(f"{API}/api/messages/inbox", headers=auth_header(token)), "收到的留言")
    check("卖家收到的留言列表包含买家咨询", isinstance(inbox_before, list) and any(m["productId"] == pid for m in inbox_before))
    reply = expect_ok(client.post(f"{API}/api/products/{pid}/messages", headers=auth_header(token), json={"content": "在的，成色很好，欢迎咨询～", "parentId": m1["id"]}), "卖家回复")
    check("卖家回复指定父留言成功", reply["parentId"] == m1["id"] and reply["replyToNickname"] == "校园卖家", f"replyTo={reply['replyToNickname']}")
    msgs = expect_ok(client.get(f"{API}/api/products/{pid}/messages"), "商品留言列表（公开）")
    check("留言列表按时间正序返回 2 条", len(msgs) == 2 and msgs[0]["id"] == m1["id"])

    print("== 10. 行为埋点 & 浏览历史")
    events = [
        {"sessionId": sid, "eventType": "EXPOSE", "sourcePage": "home", "productId": pid, "requestId": rec["requestId"]},
        {"sessionId": sid, "eventType": "CLICK", "sourcePage": "home", "productId": pid, "requestId": rec["requestId"]},
    ]
    data = expect_ok(client.post(f"{API}/api/behaviors", json=events), "批量埋点")
    check("批量埋点返回 accepted=2", data["accepted"] == 2, str(data))
    data = expect_ok(client.post(f"{API}/api/behaviors", json={"sessionId": sid, "eventType": "SEARCH", "sourcePage": "search", "searchKeyword": "iPhone"}), "单条埋点")
    check("单条埋点 accepted=1", data["accepted"] == 1)
    # 学生浏览自己发布的商品不会记 VIEW；换 buyer 账号浏览后查看历史
    buyer_login = expect_ok(client.post(f"{API}/api/auth/login", json={"username": "buyer", "password": "123456"}), "buyer 登录")
    buyer_token = buyer_login["token"]
    expect_ok(client.get(f"{API}/api/products/{pid}", headers=auth_header(buyer_token)), "buyer 浏览商品")
    hist = expect_ok(client.get(f"{API}/api/users/me/history", headers=auth_header(buyer_token)), "浏览历史")
    check("浏览历史包含刚浏览的商品且带 viewedAt", any(h["id"] == pid and h.get("viewedAt") for h in hist))

    print("== 11. 我的发布 / 状态流转 / 删除")
    mine = expect_ok(client.get(f"{API}/api/users/me/products", headers=auth_header(token)), "我的发布")
    check("我的发布包含该商品", any(p["id"] == pid for p in mine))
    st = expect_ok(client.patch(f"{API}/api/products/{pid}/status", headers=auth_header(token), json={"status": "SOLD"}), "标记已售")
    check("标记已售成功", st["status"] == "SOLD")
    r = client.patch(f"{API}/api/products/{pid}/status", headers=auth_header(token), json={"status": "ON_SALE"})
    check("已售商品禁止重新上架（40001）", r.json().get("code") == 40001, str(r.json().get("message")))
    # 卖家编辑商品（SOLD 状态仍可编辑文案）
    upd = expect_ok(client.put(f"{API}/api/products/{pid}", headers=auth_header(token), json={**payload, "title": "冒烟测试 iPhone 13 128G 95新（已编辑）"}), "编辑商品")
    check("编辑商品成功", upd["title"].endswith("（已编辑）"))
    # 越权：student 删除他人商品 → 40301
    r = client.delete(f"{API}/api/products/{pid}", headers=auth_header(student_token))
    check("非卖家删除他人商品返回 40301", r.json().get("code") == 40301, str(r.json().get("message")))
    deleted = expect_ok(client.delete(f"{API}/api/products/{pid}", headers=auth_header(token)), "删除商品")
    check("删除商品成功", deleted.get("deleted") is True)
    r = client.get(f"{API}/api/products/{pid}")
    check("删除后详情返回 40401", r.json().get("code") == 40401)

    print("\n================ 冒烟测试结果 ================")
    print(f"通过 {passed} 项，失败 {len(failed)} 项")
    if failed:
        for f in failed:
            print("  FAILED:", f)
        return 1
    print("主链路全部通过 ✔")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        print("\n[ABORT]", e)
        sys.exit(2)
    except Exception as e:  # noqa: BLE001
        print("\n[ERROR]", type(e).__name__, e)
        sys.exit(3)