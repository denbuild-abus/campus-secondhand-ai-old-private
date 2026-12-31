# -*- coding: utf-8 -*-
"""
模拟用户行为数据生成脚本（Phase 5）。

真实用户行为稀缺时，基于清洗后的商品数据集（data/clean_products.csv）构造可复现的模拟行为日志：
  - 模拟用户：每个用户有 1~2 个偏好分类、价格敏感度（低/中/高）与活跃度；
  - 行为类型：EXPOSE（曝光）、CLICK、VIEW、FAVORITE、MESSAGE、SEARCH；
  - 行为概率与用户偏好 / 商品热度 / 价格匹配度相关，带时间衰减（近 30 天），使个性化推荐有信号可学；
  - 固定随机种子保证实验可复现。

输出：
  data/mock_users.csv        模拟用户画像
  data/mock_behaviors.csv    模拟行为日志（可直接用于 evaluate_experiments.py）
  data/outputs/behavior_stats.json / behavior_stats.png

用法：
    C:\\Users\\pc\\anaconda3\\python.exe data\\generate_mock_behaviors.py --users 120 --days 30 --seed 42
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = DATA_DIR / "outputs"
CLEAN_CSV = DATA_DIR / "clean_products.csv"

EVENT_DIST = [
    ("EXPOSE", 0.40),
    ("CLICK", 0.16),
    ("VIEW", 0.24),
    ("FAVORITE", 0.10),
    ("MESSAGE", 0.05),
    ("SEARCH", 0.05),
]
POSITIVE_EVENTS = {"CLICK", "VIEW", "FAVORITE", "MESSAGE"}
PRICE_SENSITIVITY = {"low": 0.15, "medium": 0.45, "high": 0.80}  # 对高价商品的排斥强度
SEARCH_TEMPLATES = ["降噪耳机", "考研英语真题", "平板电脑", "板鞋", "羽绒服", "护眼台灯", "山地自行车", "羽毛球拍",
                    "口红", "尤克里里", "收纳盒", "智能手环", "单反相机", "教材", "斜挎包", "宿舍折叠书桌"]


def setup_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt


def main() -> int:
    parser = argparse.ArgumentParser(description="生成模拟用户行为数据")
    parser.add_argument("--users", type=int, default=120, help="模拟用户数（默认 120）")
    parser.add_argument("--days", type=int, default=30, help="行为时间跨度天数（默认 30）")
    parser.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    parser.add_argument("--min-events", type=int, default=8)
    parser.add_argument("--max-events", type=int, default=18)
    args = parser.parse_args()

    if not CLEAN_CSV.exists():
        raise SystemExit(f"未找到 {CLEAN_CSV}，请先运行 data/clean_dataset.py")
    products = pd.read_csv(CLEAN_CSV)
    if products.empty:
        raise SystemExit("clean_products.csv 为空")

    rng = np.random.default_rng(args.seed)
    now = datetime.now(timezone.utc).replace(microsecond=0, minute=0, second=0)

    # ---------- 商品抽样权重：偏好分类 × 价格可接受度 × 热度 ----------
    prices = products["price"].astype(float).to_numpy()
    price_median = float(np.median(prices))
    heat = (
        np.log1p(products["view_count"].astype(float).to_numpy())
        + 3.0 * products["favorite_count"].astype(float).to_numpy()
        + 4.0 * products["message_count"].astype(float).to_numpy()
    )
    heat = heat / (heat.max() + 1e-9)

    categories = sorted(products["category_id"].unique().tolist())
    prod_ids = products["product_id"].to_numpy()
    prod_cat = products["category_id"].to_numpy()

    user_rows: list[dict] = []
    behavior_rows: list[dict] = []
    event_counter = 1

    for i in range(args.users):
        uid = 1001 + i
        # 偏好分类：1~2 个
        pref_cats = rng.choice(categories, size=int(rng.choice([1, 2], p=[0.45, 0.55])), replace=False).tolist()
        sens = rng.choice(["low", "medium", "high"], p=[0.3, 0.45, 0.25])
        activity = float(rng.choice([0.7, 1.0, 1.35], p=[0.3, 0.5, 0.2]))
        n_events = int(np.clip(round(rng.integers(args.min_events, args.max_events + 1) * activity), args.min_events, 26))

        cat_pref = np.isin(prod_cat, pref_cats).astype(float)
        # 价格敏感用户更偏向低价商品：对高于中位数的商品降权
        price_factor = np.where(prices > price_median * 1.5, 1.0 - 0.6 * PRICE_SENSITIVITY[sens], 1.0)
        weights = (0.25 + 0.75 * cat_pref) * (0.35 + 0.65 * heat) * price_factor
        weights = np.clip(weights, 1e-4, None)
        weights = weights / weights.sum()

        # 行为时间：在 [0.3h, days*24h) 内，且越近越活跃（平方分布偏向近期）
        hours = np.sort(rng.uniform(0.3, args.days * 24.0, size=n_events))
        hours = args.days * 24.0 * (hours / (args.days * 24.0)) ** 1.35
        hours = np.clip(hours, 0.3, args.days * 24.0)
        hours = np.sort(hours)[::-1]  # 从较早到较近

        types = rng.choice(
            [e for e, _ in EVENT_DIST], size=n_events, p=[p for _, p in EVENT_DIST]
        )
        # 保证每个用户至少 3 条正向行为（便于评估）
        positive_idx = [j for j, t in enumerate(types) if t in POSITIVE_EVENTS]
        if len(positive_idx) < 3:
            for j in rng.choice(n_events, size=3 - len(positive_idx), replace=False):
                types[int(j)] = str(rng.choice(["VIEW", "CLICK", "FAVORITE"], p=[0.55, 0.3, 0.15]))

        picked = rng.choice(prod_ids, size=n_events, p=weights, replace=True)
        # 尽量让正向行为的商品不重复，便于留出法评估
        used_positive: set[int] = set()
        session_id = f"sim-u{uid}-s{rng.integers(1, 3)}"
        base_views = products.set_index("product_id")["view_count"].to_dict()
        for j in range(n_events):
            et = str(types[j])
            pid = int(picked[j])
            if et in POSITIVE_EVENTS and pid in used_positive:
                # 重新抽一个未交互过的商品
                for _ in range(10):
                    cand = int(rng.choice(prod_ids, p=weights))
                    if cand not in used_positive:
                        pid = cand
                        break
            if et in POSITIVE_EVENTS:
                used_positive.add(pid)
            hours_ago = float(round(hours[j], 2))
            event_time = now - timedelta(hours=hours_ago)
            source_page = str(rng.choice(["home", "detail", "search", "category"], p=[0.38, 0.34, 0.16, 0.12]))
            keyword = ""
            if et == "SEARCH":
                keyword = str(rng.choice(SEARCH_TEMPLATES))
            duration = int(rng.integers(1500, 26000)) if et in ("VIEW", "CLICK") else 0
            behavior_rows.append({
                "event_id": event_counter,
                "user_id": uid,
                "session_id": session_id,
                "product_id": pid if et != "SEARCH" else "",
                "event_type": et,
                "source_page": source_page,
                "search_keyword": keyword,
                "hours_ago": hours_ago,
                "event_time": event_time.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_ms": duration,
            })
            event_counter += 1

        user_rows.append({
            "user_id": uid,
            "username": f"sim_user_{uid}",
            "preferred_categories": ",".join(str(c) for c in pref_cats),
            "price_sensitivity": sens,
            "activity_level": activity,
            "event_count": n_events,
        })

    users_df = pd.DataFrame(user_rows)
    behaviors_df = pd.DataFrame(behavior_rows)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    users_df.to_csv(DATA_DIR / "mock_users.csv", index=False, encoding="utf-8-sig")
    behaviors_df.to_csv(DATA_DIR / "mock_behaviors.csv", index=False, encoding="utf-8-sig")

    # ---------- 统计 ----------
    type_counts = behaviors_df["event_type"].value_counts().to_dict()
    behaviors_df["_day"] = pd.to_datetime(behaviors_df["event_time"]).dt.date
    daily = behaviors_df.groupby("_day").size().sort_index()
    stats = {
        "seed": args.seed,
        "days": args.days,
        "users": int(len(users_df)),
        "behaviors": int(len(behaviors_df)),
        "avg_events_per_user": round(float(len(behaviors_df) / max(len(users_df), 1)), 2),
        "event_type_distribution": {k: int(v) for k, v in type_counts.items()},
        "positive_events": int(behaviors_df["event_type"].isin(POSITIVE_EVENTS).sum()),
        "positive_ratio": round(float(behaviors_df["event_type"].isin(POSITIVE_EVENTS).mean()), 4),
        "distinct_products_covered": int(behaviors_df.loc[behaviors_df["product_id"] != "", "product_id"].nunique()),
        "price_sensitivity_distribution": Counter(users_df["price_sensitivity"]).__dict__ if False else dict(Counter(users_df["price_sensitivity"])),
        "daily_avg_events": round(float(daily.mean()), 2) if len(daily) else 0.0,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "behavior_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 图表 ----------
    plt = setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), dpi=150)
    order = ["EXPOSE", "CLICK", "VIEW", "FAVORITE", "MESSAGE", "SEARCH"]
    values = [type_counts.get(t, 0) for t in order]
    palette = ["#aedbce", "#7cc2ad", "#22b98c", "#0f8a68", "#f59e0b", "#fbbf24"]
    bars = axes[0].bar(order, values, color=palette, edgecolor="white")
    axes[0].set_title("模拟行为类型分布", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[0].set_ylabel("事件数")
    axes[0].spines[["top", "right"]].set_visible(False)
    for bar, v in zip(bars, values):
        axes[0].text(bar.get_x() + bar.get_width() / 2, v + max(values) * 0.015, str(v), ha="center", fontsize=9)

    x = list(range(len(daily)))
    axes[1].plot(x, daily.values, color="#0f8a68", linewidth=2, marker="o", markersize=3.5)
    axes[1].fill_between(x, daily.values, color="#22b98c", alpha=0.14)
    axes[1].set_title("每日行为量趋势", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[1].set_xlabel("距今天数（0=最早，右端=最近）")
    axes[1].set_ylabel("事件数 / 天")
    axes[1].spines[["top", "right"]].set_visible(False)
    step = max(len(daily) // 6, 1)
    axes[1].set_xticks(x[::step])
    axes[1].set_xticklabels([str(d)[5:] for d in daily.index[::step]], rotation=0, fontsize=8)

    fig.suptitle("模拟用户行为日志统计（{} 用户 / {} 条行为 / {} 天）".format(
        stats["users"], stats["behaviors"], stats["days"]), fontsize=13, fontweight="bold", color="#0f2a22")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "behavior_stats.png", bbox_inches="tight")
    plt.close(fig)

    print(f"已生成模拟用户 {stats['users']} 个、行为 {stats['behaviors']} 条"
          f"（人均 {stats['avg_events_per_user']} 条，正向行为占比 {stats['positive_ratio'] * 100:.1f}%）")
    print(f"行为类型分布：{stats['event_type_distribution']}")
    print(f"覆盖商品 {stats['distinct_products_covered']} 件")
    print(f"已输出：{DATA_DIR / 'mock_users.csv'}")
    print(f"已输出：{DATA_DIR / 'mock_behaviors.csv'}")
    print(f"已输出：{OUTPUT_DIR / 'behavior_stats.json'} / behavior_stats.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())