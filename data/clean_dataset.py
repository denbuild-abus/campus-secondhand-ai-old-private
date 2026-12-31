# -*- coding: utf-8 -*-
"""
图文数据集清洗与统计脚本（Phase 5）。

默认从 `sql/seed.sql` 解析 24 件种子商品（覆盖 8 个分类）作为演示数据集，完成：
  1. 基础清洗：去首尾空白、压缩连续空白、价格/标题合法性校验、成色枚举归一化、品牌缺失填充；
  2. 去重：按 (标题 + 描述) 规范化文本去重；
  3. 派生统计字段：标题/描述长度、价格区间（price_band）、上架天数；
  4. 导出 `data/clean_products.csv`、`data/outputs/dataset_stats.json` 与 `data/outputs/dataset_stats.png`。

也支持清洗外部数据：
    python data/clean_dataset.py --input path/to/raw.csv
其中 CSV 至少包含 title、description、price、category_id 列（可选 condition_level / brand / image_urls 等）。

用法：
    C:\\Users\\pc\\anaconda3\\python.exe data\\clean_dataset.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
ROOT_DIR = DATA_DIR.parent
OUTPUT_DIR = DATA_DIR / "outputs"
DEFAULT_SQL = ROOT_DIR / "sql" / "seed.sql"

CATEGORY_NAMES = {
    1: "数码电子", 2: "图书教材", 3: "服饰鞋包", 4: "生活家居",
    5: "运动户外", 6: "美妆个护", 7: "乐器文玩", 8: "其他闲置",
}
VALID_CONDITIONS = ["全新", "99新", "95新", "9成新", "8成新及以下"]
PRICE_BANDS = [(0, 50, "50元以下"), (50, 200, "50-200元"), (200, 500, "200-500元"),
               (500, 1500, "500-1500元"), (1500, 10 ** 9, "1500元以上")]


# ------------------------------------------------------------------ 解析种子 SQL
def parse_seed_sql(sql_path: Path) -> pd.DataFrame:
    text = sql_path.read_text(encoding="utf-8")

    # 1) 分类
    cat_block = text[text.index("INSERT IGNORE INTO `categories`"): text.index("-- ---------- 测试用户")]
    categories: dict[int, str] = {}
    for m in re.finditer(r"\((\d+),\s*'([^']+)',\s*\d+\)", cat_block):
        categories[int(m.group(1))] = m.group(2)

    # 2) 商品
    start = text.index("INSERT IGNORE INTO `products`")
    end = text.index("-- ---------- 收藏", start)
    block = text[start:end]
    tuple_re = re.compile(
        r"\((\d+),\s*(\d+),\s*(\d+),\s*'((?:[^']|'')*)',\s*"
        r"'((?:[^']|'')*)',\s*([0-9.]+),\s*'([^']*)',\s*'([^']*)',\s*"
        r"'([^']*)',\s*'([^']*)',\s*'([A-Z_]+)',\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*"
        r"DATE_SUB\(UTC_TIMESTAMP\(\),\s*INTERVAL\s*(\d+)\s*DAY\)",
        re.S,
    )
    rows = []
    for m in tuple_re.finditer(block):
        rows.append({
            "product_id": int(m.group(1)),
            "seller_id": int(m.group(2)),
            "category_id": int(m.group(3)),
            "title": m.group(4).replace("''", "'"),
            "description": m.group(5).replace("''", "'"),
            "price": float(m.group(6)),
            "condition_level": m.group(7),
            "brand": m.group(8),
            "cover_image": m.group(9),
            "image_urls": m.group(10),
            "status": m.group(11),
            "view_count": int(m.group(12)),
            "favorite_count": int(m.group(13)),
            "message_count": int(m.group(14)),
            "vector_synced": int(m.group(15)),
            "age_days": int(m.group(16)),
        })
    df = pd.DataFrame(rows)
    df["category_name"] = df["category_id"].map(lambda c: categories.get(int(c), f"分类{c}"))
    return df


def load_external_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"title", "description", "price", "category_id"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"输入 CSV 缺少必要列：{sorted(missing)}")
    if "product_id" not in df.columns:
        df["product_id"] = range(1, len(df) + 1)
    if "seller_id" not in df.columns:
        df["seller_id"] = 0
    if "condition_level" not in df.columns:
        df["condition_level"] = "95新"
    if "brand" not in df.columns:
        df["brand"] = ""
    if "cover_image" not in df.columns:
        df["cover_image"] = ""
    if "image_urls" not in df.columns:
        df["image_urls"] = "[]"
    if "status" not in df.columns:
        df["status"] = "ON_SALE"
    for col in ("view_count", "favorite_count", "message_count", "vector_synced", "age_days"):
        if col not in df.columns:
            df[col] = 0
    df["category_name"] = df["category_id"].map(lambda c: CATEGORY_NAMES.get(int(c), f"分类{c}"))
    return df


# ------------------------------------------------------------------ 清洗规则
def clean_text(value) -> str:
    s = "" if value is None or (isinstance(value, float) and np.isnan(value)) else str(value)
    s = s.replace("''", "'")
    s = re.sub(r"[\t\r\n]+", " ", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip()


def normalize_condition(value: str) -> str:
    raw = clean_text(value)
    if raw in VALID_CONDITIONS:
        return raw
    if not raw:
        return "9成新"
    if "全新" in raw or "未拆" in raw or "未使用" in raw:
        return "全新"
    if raw.startswith("99") or "几乎全新" in raw:
        return "99新"
    if raw.startswith("95") or "九五" in raw:
        return "95新"
    if raw.startswith("9") or "九成" in raw:
        return "9成新"
    return "8成新及以下"


def price_band(price: float) -> str:
    for low, high, label in PRICE_BANDS:
        if low <= price < high:
            return label
    return PRICE_BANDS[-1][2]


def clean_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    raw_total = int(len(df))
    df = df.copy()

    # 1) 基础清洗
    df["title"] = df["title"].map(clean_text)
    df["description"] = df["description"].map(clean_text)
    df["brand"] = df["brand"].map(clean_text)
    df["condition_level"] = df["condition_level"].map(normalize_condition)
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["category_id"] = pd.to_numeric(df["category_id"], errors="coerce")

    invalid_mask = (
        df["title"].str.len().lt(2)
        | df["description"].str.len().lt(5)
        | df["price"].isna()
        | df["price"].le(0)
        | df["category_id"].isna()
    )
    dropped_invalid = int(invalid_mask.sum())
    df = df[~invalid_mask].copy()

    # 2) 去重（标题 + 描述 规范化后作为指纹）
    df["_fingerprint"] = (df["title"].str.lower() + "||" + df["description"].str.lower())
    dup_mask = df.duplicated(subset="_fingerprint", keep="first")
    dropped_duplicates = int(dup_mask.sum())
    df = df[~dup_mask].drop(columns="_fingerprint").copy()

    # 3) 派生字段
    df["title_len"] = df["title"].str.len().astype(int)
    df["desc_len"] = df["description"].str.len().astype(int)
    df["price"] = df["price"].round(2)
    df["price_band"] = df["price"].map(price_band)
    df["brand"] = df["brand"].replace("", "无品牌")
    df["condition_level"] = pd.Categorical(df["condition_level"], categories=VALID_CONDITIONS, ordered=True)
    try:
        df["image_count"] = df["image_urls"].map(lambda s: len(json.loads(s or "[]")))
    except Exception:
        df["image_count"] = 1
    df["category_name"] = df["category_id"].astype(int).map(lambda c: CATEGORY_NAMES.get(c, f"分类{c}"))
    df = df.sort_values("product_id").reset_index(drop=True)

    # 4) 统计
    cat_counts = Counter(df["category_name"])
    cond_counts = Counter(df["condition_level"].astype(str))
    prices = df["price"].astype(float)
    stats = {
        "raw_total": raw_total,
        "clean_total": int(len(df)),
        "dropped_invalid": dropped_invalid,
        "dropped_duplicates": dropped_duplicates,
        "category_count": len(cat_counts),
        "category_distribution": dict(sorted(cat_counts.items(), key=lambda x: -x[1])),
        "condition_distribution": {c: cond_counts.get(c, 0) for c in VALID_CONDITIONS},
        "price_band_distribution": {b[2]: int(((prices >= b[0]) & (prices < b[1])).sum()) for b in PRICE_BANDS},
        "price": {
            "min": float(prices.min()), "max": float(prices.max()),
            "mean": round(float(prices.mean()), 2), "median": float(prices.median()),
            "p25": float(prices.quantile(0.25)), "p75": float(prices.quantile(0.75)),
        },
        "text": {
            "avg_title_len": round(float(df["title_len"].mean()), 2),
            "avg_desc_len": round(float(df["desc_len"].mean()), 2),
            "max_title_len": int(df["title_len"].max()),
            "max_desc_len": int(df["desc_len"].max()),
        },
        "missing_brand_count": int((df["brand"] == "无品牌").sum()),
        "avg_images_per_product": round(float(df["image_count"].mean()), 2),
        "total_views": int(df["view_count"].sum()),
        "total_favorites": int(df["favorite_count"].sum()),
        "total_messages": int(df["message_count"].sum()),
    }
    return df, stats


def setup_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt


def plot_dataset_stats(df: pd.DataFrame, stats: dict, out_path: Path) -> None:
    plt = setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), dpi=150)

    cats = stats["category_distribution"]
    names = list(cats.keys())
    values = list(cats.values())
    colors = ["#0f8a68", "#22b98c", "#4aa98d", "#7cc2ad", "#aedbce", "#f59e0b", "#fbbf24", "#e5e7eb"][: len(names)]
    bars = axes[0].barh(names[::-1], values[::-1], color=colors[::-1], edgecolor="white")
    axes[0].set_title("数据集分类分布（件）", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[0].set_xlabel("商品数")
    axes[0].spines[["top", "right"]].set_visible(False)
    for bar, v in zip(bars, values[::-1]):
        axes[0].text(bar.get_width() + 0.08, bar.get_y() + bar.get_height() / 2, str(v), va="center", fontsize=9)

    axes[1].hist(df["price"].astype(float), bins=10, color="#22b98c", edgecolor="white", alpha=0.9)
    axes[1].axvline(stats["price"]["median"], color="#f59e0b", linestyle="--", linewidth=1.6,
                    label=f"中位数 ¥{stats['price']['median']:.0f}")
    axes[1].set_title("数据集价格分布（元）", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[1].set_xlabel("价格（元）")
    axes[1].set_ylabel("商品数")
    axes[1].legend(frameon=False, fontsize=9)
    axes[1].spines[["top", "right"]].set_visible(False)

    fig.suptitle("图文数据集清洗结果统计", fontsize=13.5, fontweight="bold", color="#0f2a22")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="二手商品图文数据集清洗与统计")
    parser.add_argument("--sql", default=str(DEFAULT_SQL), help="种子 SQL 路径（默认 sql/seed.sql）")
    parser.add_argument("--input", default="", help="可选：外部 CSV 路径（title, description, price, category_id 必需）")
    parser.add_argument("--out", default=str(DATA_DIR / "clean_products.csv"), help="清洗后 CSV 输出路径")
    args = parser.parse_args()

    if args.input:
        raw = load_external_csv(Path(args.input))
        source = args.input
    else:
        raw = parse_seed_sql(Path(args.sql))
        source = args.sql

    clean, stats = clean_dataset(raw)
    stats["source"] = source

    out_csv = Path(args.out)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(out_csv, index=False, encoding="utf-8-sig")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "dataset_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_dataset_stats(clean, stats, OUTPUT_DIR / "dataset_stats.png")

    print(f"原始记录 {stats['raw_total']} 条 -> 清洗后 {stats['clean_total']} 条"
          f"（非法 {stats['dropped_invalid']} 条，重复 {stats['dropped_duplicates']} 条）")
    print(f"分类 {stats['category_count']} 个：{stats['category_distribution']}")
    print(f"价格：min={stats['price']['min']:.0f} max={stats['price']['max']:.0f} "
          f"mean={stats['price']['mean']:.1f} median={stats['price']['median']:.0f}")
    print(f"文本：平均标题 {stats['text']['avg_title_len']} 字，平均描述 {stats['text']['avg_desc_len']} 字；"
          f"无品牌 {stats['missing_brand_count']} 件")
    print(f"已输出：{out_csv}")
    print(f"已输出：{OUTPUT_DIR / 'dataset_stats.json'}")
    print(f"已输出：{OUTPUT_DIR / 'dataset_stats.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())