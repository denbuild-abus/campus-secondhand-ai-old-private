# -*- coding: utf-8 -*-
"""
前端端到端验收脚本（Playwright + 本机 Chrome，无头模式）。

前置：ai-service(8000)、backend(8080)、frontend vite(5173) 均已启动。
用法：
    C:\\Users\\pc\\anaconda3\\python.exe scripts\\frontend-e2e.py

脚本会走一遍主链路并输出截图到 docs/screenshots/：
  首页 -> 登录(student) -> 发布闲置(上传图片 + AI 生成文案) -> 商品详情(收藏 + 留言)
  -> 文字搜索 -> 以图搜物 -> 个人中心(发布/收藏/历史/留言) -> 退出登录
  -> 登录(buyer) -> 404 页
结束时自动删除本次发布的测试商品，并汇总控制台报错。
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("WEB_BASE", "http://127.0.0.1:5173")
API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8080")
SHOTS = ROOT / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
SAMPLE_IMAGE = ROOT / "backend" / "uploads" / "products" / "p01.png"

from playwright.sync_api import sync_playwright  # noqa: E402

results: list[tuple[str, bool, str]] = []
console_errors: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(("  [PASS] " if ok else "  [FAIL] ") + name + (f" -> {detail}" if detail else ""))


def shot(page, name: str) -> None:
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)
    print(f"  [SHOT] docs/screenshots/{name}.png")


def wait_settled(page, ms: int = 700) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "favicon" not in msg.text
            else None,
        )
        page.on("pageerror", lambda err: console_errors.append(f"pageerror: {err}"))

        # ---------- 1. 首页 ----------
        print("== 1. 首页（分类 / 猜你喜欢 / 全部商品）")
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.wait_for_selector(".recommend__grid .product-card", timeout=20000)
        page.wait_for_selector("#all-products .product-card", timeout=20000)
        rec_count = page.locator("#recommend .recommend__grid .product-card").count()
        all_count = page.locator("#all-products .product-card").count()
        check("首页「猜你喜欢」渲染推荐商品", rec_count == 8, f"n={rec_count}")
        check("首页全部商品网格渲染", all_count >= 12, f"n={all_count}")
        check("首页分类导航渲染 8 个分类 + 全部", page.locator(".category-pill").count() == 9,
              f"n={page.locator('.category-pill').count()}")
        page.locator(".category-pill", has_text="数码电子").click()
        wait_settled(page)
        check("切换分类后展示分类推荐", "\u6570\u7801\u7535\u5b50" in page.locator("#recommend").inner_text(),
              page.locator("#recommend .section-title").inner_text())
        page.locator(".category-pill", has_text="全部").click()
        wait_settled(page)
        shot(page, "01-home")

        # ---------- 2. 路由守卫 & 登录 ----------
        print("== 2. 路由守卫 & 登录")
        page.goto(f"{BASE_URL}/profile", wait_until="networkidle")
        page.wait_for_url(re.compile(r"/login"), timeout=10000)
        check("未登录访问 /profile 被重定向到登录页", "/login" in page.url and "redirect" in page.url, page.url)
        shot(page, "06-login")
        page.locator(".demo-item", has_text="student").click()
        page.locator("button.auth-submit").click()
        page.wait_for_url(re.compile(r"/profile"), timeout=15000)
        wait_settled(page)
        token = page.evaluate("localStorage.getItem('sh_token')")
        check("演示账号 student 登录成功并持久化 JWT", bool(token), f"tokenLen={len(token or '')}")
        check("登录后跳回 redirect 页面 /profile", page.url.endswith("/profile"), page.url)
        page.wait_for_selector(".profile-panel .row-item, .profile-panel .empty-box", timeout=15000)
        shot(page, "07-profile-products")

        # ---------- 3. 发布闲置 + AI 文案 ----------
        print("== 3. 发布闲置（上传图片 + AI 一键文案）")
        page.goto(f"{BASE_URL}/publish", wait_until="networkidle")
        page.wait_for_selector(".upload-add", timeout=10000)
        page.locator("input[type=file]").set_input_files(str(SAMPLE_IMAGE))
        page.wait_for_selector(".upload-tile img", timeout=30000)
        check("上传商品图片后生成缩略图", page.locator(".upload-tile").count() == 1)
        check("首图自动标记为封面", page.locator(".upload-tile__cover").count() == 1)

        ai_btn = page.locator(".ai-card__btn")
        ai_btn.click()
        page.wait_for_selector(".ai-result", timeout=90000)
        wait_settled(page, 400)
        title_val = page.locator(".publish__form input").first.input_value()
        desc_val = page.locator(".publish__form textarea").first.input_value()
        check("AI 生成文案并自动回填标题", len(title_val) >= 4, f"title={title_val[:36]}...")
        check("AI 生成文案并自动回填描述", len(desc_val) >= 10, f"descLen={len(desc_val)}")
        check("AI 结果面板展示（含降级标记）", page.locator(".ai-result").is_visible(),
              page.locator(".ai-result__head").inner_text().replace("\n", " "))

        # 价格
        price_input = page.locator(".publish__form .el-input-number input").first
        price_input.click()
        price_input.fill("1999")
        price_input.press("Tab")
        # 分类兜底：若 AI 没带出分类则手动选择
        select_btn_text = page.locator(".publish__form .el-select").first.inner_text()
        if "请选择分类" in select_btn_text:
            page.locator(".publish__form .el-select").first.click()
            page.locator(".el-select-dropdown__item:visible").first.click()
        # 品牌
        brand_input = page.locator(".publish__form .el-form-item", has_text="品牌").locator("input")
        brand_input.fill("Apple")
        shot(page, "03-publish")

        page.locator(".publish__submit button", has_text="立即发布").click()
        page.wait_for_url(re.compile(r"/products/\d+"), timeout=30000)
        wait_settled(page)
        product_id = int(re.search(r"/products/(\d+)", page.url).group(1))
        detail_title = page.locator(".detail__title").inner_text()
        check("发布成功并自动跳转商品详情", product_id > 0, f"productId={product_id}")
        check("详情页展示刚发布的标题", title_val[:12] in detail_title, detail_title[:40])

        # ---------- 4. 详情页（卖家视角） ----------
        print("== 4. 商品详情（卖家视角：编辑入口 / 留言限制 / 相似推荐）")
        page.wait_for_selector(".detail__seller", timeout=10000)
        check("卖家本人看到「编辑商品」入口", page.locator(".detail__actions button", has_text="编辑商品").count() == 1)
        check("卖家本人看到商品归属提示", page.locator(".detail__owner-tip").count() == 1)
        page.locator(".msg-editor textarea").fill("卖家自问自答应被禁止")
        check("卖家未选择回复对象时禁止直接留言", page.locator(".msg-editor button", has_text="发送留言").is_disabled())
        page.wait_for_selector(".section .recommend__grid .product-card", timeout=15000)
        similar_n = page.locator(".section .recommend__grid .product-card").count()
        check("详情页相似商品推荐渲染", similar_n > 0, f"n={similar_n}")
        shot(page, "04-detail")

        # ---------- 5. 文字搜索 ----------
        print("== 5. 文字搜索（向量检索 + 匹配度）")
        page.goto(f"{BASE_URL}/search?q=%E8%80%B3%E6%9C%BA", wait_until="networkidle")
        page.wait_for_selector(".result-grid .product-card, .result-grid ~ .empty-box, .empty-box", timeout=20000)
        wait_settled(page)
        text_n = page.locator(".result-grid .product-card").count()
        check("文字搜索「耳机」返回结果", text_n > 0, f"n={text_n}")
        check("搜索结果卡片展示匹配度百分比", page.locator(".product-card__sim").count() > 0,
              page.locator(".product-card__sim").first.inner_text() if text_n else "")
        shot(page, "05-search-text")

        # ---------- 6. 以图搜物 ----------
        print("== 6. 以图搜物（弹窗上传 → 向量检索）")
        page.goto(f"{BASE_URL}/search?mode=image", wait_until="networkidle")
        page.wait_for_selector(".image-query", timeout=10000)
        check("直接访问 image 模式时引导选择图片", page.locator(".empty-box", has_text="上传一张图片").count() == 1)
        page.locator(".image-query__actions button").first.click()
        page.wait_for_selector(".el-dialog", timeout=10000)
        page.locator(".el-dialog input[type=file]").set_input_files(str(SAMPLE_IMAGE))
        page.wait_for_selector(".el-dialog .preview__img", timeout=10000)
        page.locator(".el-dialog .hint-field input").fill("手机")
        page.locator(".el-dialog__footer button", has_text="开始以图搜物").click()
        page.wait_for_selector(".result-grid .product-card", timeout=45000)
        wait_settled(page)
        img_n = page.locator(".result-grid .product-card").count()
        check("以图搜物返回相似商品", img_n > 0, f"n={img_n}")
        check("以图结果带匹配度标签", page.locator(".product-card__sim").count() > 0,
              page.locator(".product-card__sim").first.inner_text())
        shot(page, "08-search-image")

        # ---------- 7. 个人中心 ----------
        print("== 7. 个人中心（发布 / 收藏 / 历史 / 留言）")
        page.goto(f"{BASE_URL}/profile", wait_until="networkidle")
        page.wait_for_selector(".profile-panel .row-item", timeout=15000)
        first_title = page.locator(".profile-panel .row-item__title").first.inner_text()
        check("我的发布包含刚发布的商品", title_val[:12] in first_title or any(
            title_val[:10] in t for t in page.locator(".profile-panel .row-item__title").all_inner_texts()
        ), first_title[:40])
        check("我的发布操作按钮齐全（编辑/下架/已售/删除）",
              page.locator(".profile-panel .row-item").first.locator("button").count() >= 4)

        page.locator(".el-tabs__item", has_text="我的收藏").click()
        page.wait_for_selector(".fav-card, .profile-panel .empty-box", timeout=15000)
        fav_n = page.locator(".fav-card").count()
        if fav_n > 0:
            check("我的收藏列表渲染", fav_n > 0, f"n={fav_n}")
        else:
            check("无收藏时展示空态引导", page.locator(".profile-panel .empty-box", has_text="还没有收藏任何闲置").count() == 1)
        shot(page, "09-profile-favorites")

        page.locator(".el-tabs__item", has_text="浏览历史").click()
        page.wait_for_selector(".profile-panel .row-item", timeout=15000)
        check("浏览历史列表渲染", page.locator(".profile-panel .row-item").count() > 0,
              f"n={page.locator('.profile-panel .row-item').count()}")
        shot(page, "10-profile-history")

        page.locator(".el-tabs__item", has_text="收到的留言").click()
        page.wait_for_selector(".inbox-item, .profile-panel .empty-box", timeout=15000)
        inbox_n = page.locator(".inbox-item").count()
        check("收到的留言列表渲染（种子留言 + 刚发布商品的自留言过滤）", inbox_n >= 1, f"n={inbox_n}")
        shot(page, "11-profile-inbox")

        # ---------- 8. 退出登录 & buyer 登录 ----------
        print("== 8. 退出登录 & buyer 登录")
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.locator(".navbar__user").click()
        page.locator(".el-dropdown-menu__item", has_text="退出登录").click()
        wait_settled(page, 500)
        check("退出登录后清空 token 并显示登录按钮",
              page.evaluate("localStorage.getItem('sh_token')") is None
              and page.locator(".navbar__actions button", has_text="登录").count() == 1)

        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.locator(".demo-item", has_text="buyer").click()
        page.locator("button.auth-submit").click()
        page.wait_for_url(re.compile(r"127\.0\.0\.1:5173/$"), timeout=15000)
        wait_settled(page)
        page.wait_for_selector(".recommend__grid .product-card", timeout=15000)
        reasons = page.locator("#recommend .product-card__reason").all_inner_texts()
        check("buyer 登录后首页推荐为个性化理由",
              any("浏览兴趣" in r for r in reasons), " | ".join(sorted(set(r.strip() for r in reasons))[:3]))
        shot(page, "02-home-buyer")

        # ---------- 8.1 买家视角：详情页收藏 + 留言 ----------
        print("== 8.1 买家视角：收藏 + 留言")
        page.goto(f"{BASE_URL}/products/{product_id}", wait_until="networkidle")
        page.wait_for_selector(".detail__seller", timeout=15000)
        page.locator(".detail__fav-btn").click()
        page.wait_for_function(
            "() => document.querySelector('.detail__fav-btn')?.innerText.includes('已收藏')", timeout=10000
        )
        check("买家点击收藏后按钮变为「已收藏」", "已收藏" in page.locator(".detail__fav-btn").inner_text())
        check("收藏数同步 +1", page.locator(".detail__meta strong").nth(1).inner_text() == "1",
              page.locator(".detail__meta strong").nth(1).inner_text())
        before_msgs = page.locator(".msg-item").count()
        page.locator(".msg-editor textarea").fill("同学你好，请问可以当面交易吗？")
        page.locator(".msg-editor button", has_text="发送留言").click()
        page.wait_for_function(
            f"() => document.querySelectorAll('.msg-item').length > {before_msgs}", timeout=10000
        )
        check("买家发表留言成功并出现在列表", page.locator(".msg-item").count() == before_msgs + 1,
              f"n={page.locator('.msg-item').count()}")
        shot(page, "04b-detail-buyer")

        page.goto(f"{BASE_URL}/profile?tab=favorites", wait_until="networkidle")
        page.wait_for_selector(".fav-card", timeout=15000)
        check("买家「我的收藏」包含刚才收藏的商品",
              any(title_val[:10] in t for t in page.locator(".fav-card__title").all_inner_texts()),
              f"n={page.locator('.fav-card').count()}")
        shot(page, "09b-profile-favorites-buyer")

        page.locator(".el-tabs__item", has_text="浏览历史").click()
        page.wait_for_selector(".profile-panel .row-item", timeout=15000)
        check("买家「浏览历史」包含刚浏览的商品",
              any(title_val[:10] in t for t in page.locator(".profile-panel .row-item__title").all_inner_texts()))
        shot(page, "10b-profile-history-buyer")

        # ---------- 9. 404 ----------
        print("== 9. 404 页面")
        page.goto(f"{BASE_URL}/this-page-does-not-exist", wait_until="networkidle")
        page.wait_for_selector(".notfound__code", timeout=10000)
        check("未知路由展示 404 页面", "404" in page.locator(".notfound__code").inner_text().replace("\n", ""))
        shot(page, "12-notfound")

        # ---------- 10. 卖家视角：收到买家留言 + 删除测试商品 ----------
        print("== 10. 卖家回复留言并清理测试数据")
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.locator(".navbar__user").click()
        page.locator(".el-dropdown-menu__item", has_text="退出登录").click()
        wait_settled(page, 500)
        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.locator(".demo-item", has_text="student").click()
        page.locator("button.auth-submit").click()
        page.wait_for_url(re.compile(r"127\.0\.0\.1:5173/$"), timeout=15000)

        page.goto(f"{BASE_URL}/profile?tab=inbox", wait_until="networkidle")
        page.wait_for_selector(".inbox-item, .empty-box", timeout=15000)
        wait_settled(page, 500)
        buyer_msg = page.locator(".inbox-item", has_text="当面交易")
        check("卖家在「收到的留言」看到买家咨询", buyer_msg.count() >= 1, f"n={page.locator('.inbox-item').count()}")
        if buyer_msg.count():
            buyer_msg.first.locator("button", has_text="去回复").click()
            page.wait_for_url(re.compile(rf"/products/{product_id}"), timeout=15000)
            page.wait_for_selector(".detail__seller", timeout=15000)
            wait_settled(page, 600)
            page.locator(".msg-item", has_text="当面交易").locator("button", has_text="回复").click()
            page.wait_for_selector(".msg-editor__reply", timeout=5000)
            page.locator(".msg-editor textarea").fill("可以的，明天下午图书馆门口见～")
            page.locator(".msg-editor button", has_text="发送留言").click()
            page.wait_for_selector(".msg-item.is-reply", timeout=10000)
            check("卖家针对买家留言回复成功", page.locator(".msg-item.is-reply").count() >= 1,
                  page.locator(".msg-item.is-reply .msg-item__content").first.inner_text()[:24])
            shot(page, "04c-detail-replied")

        student_token = page.evaluate("localStorage.getItem('sh_token')")
        resp = context.request.delete(
            f"{API_BASE}/api/products/{product_id}",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        check("清理本次 E2E 发布的测试商品", resp.ok and resp.json().get("code") == 0,
              f"HTTP {resp.status}")

        context.close()
        browser.close()

    print("\n================ 前端 E2E 结果 ================")
    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    print(f"通过 {passed} 项，失败 {failed} 项")
    if console_errors:
        print(f"控制台报错 {len(console_errors)} 条：")
        for err in console_errors[:10]:
            print("  -", err[:200])
    else:
        print("控制台无报错 ✔")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())