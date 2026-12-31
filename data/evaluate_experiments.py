# -*- coding: utf-8 -*-
"""
检索与推荐离线评估脚本（Phase 5）。

一、跨模态检索评估（向量语义检索 vs 关键词字面检索）
  - 在 24 件商品上人工构造 24 条查询（每条标注相关商品集合，支持一查多相关）；
  - 向量检索：复用 ai-service 的 MockClipEncoder + VectorStore（与线上一致的 target="text"）；
  - 关键词基线：模拟 MySQL LIKE 语义（按空格切词，子串命中计分，热度破平）；
  - 指标：Precision@K、Recall@K（K=1/3/5，并给出 K=1..5 曲线）、MRR@10。

二、推荐算法评估（基于模拟行为数据 data/mock_behaviors.csv）
  - 留出法：每个模拟用户最近一条正向行为作为 holdout，之前的行为作为 user_history；
  - 对比系统：
      * 随机推荐（基线）
      * 热门推荐（基线：log1p(view) + 3*favorite + 4*message）
      * 最新推荐（基线：按上架时间倒序）
      * 多路加权推荐（本文：复用 ai-service 的 Recommender，向量+兴趣+同分类+热门+最新）
  - 指标：Precision@K、Recall@K、NDCG@K、HitRate@K、Coverage（K=8）；
  - 消融/敏感性分析：改变兴趣向量权重 rec_w_interest，观察 Recall@8 / NDCG@8 变化。

输出（data/outputs/）：
  retrieval_comparison.csv / retrieval_comparison.png
  recommend_comparison.csv / recommend_comparison.png
  weight_sensitivity.csv     / weight_sensitivity.png
  experiment_metrics.json

用法：
    C:\\Users\\pc\\anaconda3\\python.exe data\\evaluate_experiments.py
前置：先运行 data/clean_dataset.py 与 data/generate_mock_behaviors.py。
"""
from __future__ import annotations

import json
import math
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
ROOT_DIR = DATA_DIR.parent
OUTPUT_DIR = DATA_DIR / "outputs"
CLEAN_CSV = DATA_DIR / "clean_products.csv"
BEHAVIOR_CSV = DATA_DIR / "mock_behaviors.csv"

AI_DIR = ROOT_DIR / "ai-service"
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from app.config import Settings  # noqa: E402
from app.services.clip_encoder import MockClipEncoder, normalize  # noqa: E402
from app.services.recommender import Recommender  # noqa: E402
from app.services.vector_store import VectorStore  # noqa: E402

TOP_K_REC = 8
RETRIEVAL_KS = [1, 2, 3, 4, 5]

# ------------------------------------------------------------------ 检索评测集
# 查询 -> 相关商品 id（依据 data/clean_products.csv 的 24 件种子商品人工标注）
RETRIEVAL_QRELS: list[tuple[str, list[int]]] = [
    ("降噪耳机", [3]),
    ("头戴式蓝牙耳机", [3]),          # 标题写作“头戴式降噪耳机”，字面不连续，考察同义归并
    ("平板电脑 上网课", [2]),          # 标题为“iPad…学习网课平板”
    ("游戏机 switch", [6]),
    ("单反相机", [7]),
    ("摄影入门 相机", [7]),
    ("考研英语真题", [8, 11]),        # 考研英语一真题 + 四级英语真题（一查多相关）
    ("高等数学教材", [10]),
    ("数据结构 教材", [9]),
    ("Nike 板鞋", [13]),
    ("羽绒服", [15]),
    ("连帽卫衣", [12]),
    ("单肩斜挎包", [14]),
    ("护眼台灯", [16]),
    ("桌面收纳盒", [17]),
    ("香薰蜡烛", [18]),
    ("山地自行车", [19]),
    ("羽毛球拍", [20]),
    ("口红", [21]),
    ("护肤品 精华", [22]),            # 标题为“兰蔻 小黑瓶精华…”，描述含“肌底精华”
    ("尤克里里", [23]),
    ("折叠书桌", [24]),
    ("智能手环", [5]),
    ("无线键盘", [4]),
    ("苹果手机", [1]),                # 标题为 "iPhone 13"，考察“苹果手机→手机”同义归并
]


def setup_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt


# ------------------------------------------------------------------ 向量库构建
def build_vector_store(products: pd.DataFrame, encoder: MockClipEncoder, settings: Settings, storage_dir: Path) -> VectorStore:
    store = VectorStore(dim=settings.embedding_dim, storage_dir=str(storage_dir))
    img_dir = ROOT_DIR / "backend" / "uploads" / "products"
    for _, row in products.iterrows():
        pid = int(row["product_id"])
        title = str(row["title"])
        desc = str(row["description"])
        category_name = str(row["category_name"])
        text = " ".join(x for x in [title, category_name, desc] if x).strip()
        txt_vec = encoder.encode_text(text)
        img_path = img_dir / f"p{pid:02d}.png"
        if img_path.exists():
            img_vec = encoder.encode_image_path(str(img_path))
        else:
            img_vec = np.zeros(settings.embedding_dim, dtype=np.float32)
        fusion = normalize(settings.fusion_image_weight * img_vec + settings.fusion_text_weight * txt_vec)
        meta = {
            "title": title, "description": desc, "category_id": int(row["category_id"]),
            "category_name": category_name, "price": float(row["price"]),
            "condition_level": str(row["condition_level"]), "status": str(row.get("status", "ON_SALE")),
        }
        store.upsert(pid, img_vec, txt_vec, meta, fusion_vec=fusion)
    return store


# ------------------------------------------------------------------ 检索评估
def keyword_search(query: str, products: pd.DataFrame, top_k: int = 10) -> list[int]:
    """模拟 MySQL LIKE 关键词基线：按空格切词，子串命中计分，热度破平。"""
    tokens = [t for t in re.split(r"\s+", query.strip().lower()) if t]
    if not tokens:
        return []
    scored: list[tuple[float, float, int]] = []
    for _, row in products.iterrows():
        hay = " ".join(str(x) for x in [row["title"], row["description"], row["category_name"]]).lower()
        hit = sum(1 for tok in tokens if tok in hay)
        if hit > 0:
            heat = math.log1p(float(row["view_count"])) + 3.0 * float(row["favorite_count"]) + 4.0 * float(row["message_count"])
            scored.append((float(hit), heat, int(row["product_id"])))
    scored.sort(key=lambda x: (-x[0], -x[1], -x[2]))
    return [pid for _, _, pid in scored[:top_k]]


def vector_search(query: str, encoder: MockClipEncoder, store: VectorStore, top_k: int = 10) -> list[int]:
    qvec = encoder.encode_text(query)
    hits = store.search(qvec, top_k=top_k, target="text")  # 与 ai-service mock 模式一致
    return [int(h["product_id"]) for h in hits]


def retrieval_metrics_for_ranked(ranked: list[int], relevant: list[int], ks: list[int]) -> dict[str, float]:
    rel = set(relevant)
    out: dict[str, float] = {}
    for k in ks:
        top = ranked[:k]
        hits = sum(1 for pid in top if pid in rel)
        out[f"precision@{k}"] = hits / k
        out[f"recall@{k}"] = hits / max(len(rel), 1)
    rr = 0.0
    for rank, pid in enumerate(ranked[:10], start=1):
        if pid in rel:
            rr = 1.0 / rank
            break
    out["mrr@10"] = rr
    return out


def evaluate_retrieval(products: pd.DataFrame, encoder: MockClipEncoder, store: VectorStore) -> tuple[pd.DataFrame, dict]:
    systems = {
        "向量语义检索（CLIP 向量 + 同义归并）": lambda q: vector_search(q, encoder, store, top_k=max(RETRIEVAL_KS)),
        "关键词字面检索（LIKE 基线）": lambda q: keyword_search(q, products, top_k=max(RETRIEVAL_KS)),
    }
    per_query: list[dict] = []
    summary_rows: list[dict] = []
    raw_lookup: dict[str, dict[str, float]] = {}
    for sys_name, fn in systems.items():
        metrics_list = []
        for query, rel in RETRIEVAL_QRELS:
            ranked = fn(query)
            m = retrieval_metrics_for_ranked(ranked, rel, RETRIEVAL_KS)
            metrics_list.append(m)
            per_query.append({"system": sys_name, "query": query, "relevant": ",".join(map(str, rel)),
                              "top5": ",".join(map(str, ranked[:5])), **{k: round(v, 4) for k, v in m.items()}})
        avg = {k: float(np.mean([m[k] for m in metrics_list])) for k in metrics_list[0]}
        raw_lookup[sys_name] = avg
        summary_rows.append({
            "system": sys_name,
            "queries": len(RETRIEVAL_QRELS),
            "P@1": round(avg["precision@1"], 4), "R@1": round(avg["recall@1"], 4),
            "P@3": round(avg["precision@3"], 4), "R@3": round(avg["recall@3"], 4),
            "P@5": round(avg["precision@5"], 4), "R@5": round(avg["recall@5"], 4),
            "MRR@10": round(avg["mrr@10"], 4),
        })
    return pd.DataFrame(summary_rows), {"summary": raw_lookup, "per_query": per_query}


def plot_retrieval(summary: pd.DataFrame, raw_lookup: dict) -> None:
    plt = setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=150)

    # 左图：P@5 / R@5 / MRR@10 分组柱状
    metrics = ["precision@5", "recall@5", "mrr@10"]
    metric_labels = ["Precision@5", "Recall@5", "MRR@10"]
    systems = list(raw_lookup.keys())
    colors = ["#0f8a68", "#f59e0b"]
    x = np.arange(len(metrics))
    width = 0.36
    for i, sys_name in enumerate(systems):
        vals = [raw_lookup[sys_name][m] for m in metrics]
        bars = axes[0].bar(x + (i - 0.5) * width, vals, width, label=sys_name, color=colors[i], edgecolor="white")
        for bar, v in zip(bars, vals):
            axes[0].text(bar.get_x() + bar.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", fontsize=8.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(metric_labels, fontsize=9.5)
    axes[0].set_ylim(0, 1.28)
    axes[0].set_ylabel("指标值")
    axes[0].set_title(f"整体检索指标对比（{len(RETRIEVAL_QRELS)} 条查询）", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[0].legend(frameon=False, fontsize=8.5, loc="upper left")
    axes[0].spines[["top", "right"]].set_visible(False)
    axes[0].grid(axis="y", linestyle=":", alpha=0.45)

    # 右图：Recall@K 曲线
    for i, sys_name in enumerate(systems):
        ys = [raw_lookup[sys_name][f"recall@{k}"] for k in RETRIEVAL_KS]
        axes[1].plot(RETRIEVAL_KS, ys, marker="o", linewidth=2.2, color=colors[i], label=sys_name)
        for k, y in zip(RETRIEVAL_KS, ys):
            axes[1].annotate(f"{y:.2f}", (k, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color=colors[i])
    axes[1].set_xticks(RETRIEVAL_KS)
    axes[1].set_xlabel("Top-K")
    axes[1].set_ylabel("Recall@K")
    axes[1].set_ylim(0, 1.15)
    axes[1].set_title("Recall@K 随 K 变化曲线", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[1].legend(frameon=False, fontsize=8.5, loc="lower right")
    axes[1].spines[["top", "right"]].set_visible(False)
    axes[1].grid(linestyle=":", alpha=0.45)

    fig.suptitle("跨模态检索离线评估：向量语义检索 vs 关键词基线", fontsize=13.5, fontweight="bold", color="#0f2a22")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "retrieval_comparison.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ 推荐评估
def build_candidates(products: pd.DataFrame, anchor: datetime) -> list[dict]:
    candidates: list[dict] = []
    for _, row in products.iterrows():
        created = anchor - timedelta(days=float(row["age_days"]))
        candidates.append({
            "id": int(row["product_id"]),
            "seller_id": int(row["seller_id"]),
            "category_id": int(row["category_id"]),
            "category_name": str(row["category_name"]),
            "title": str(row["title"]),
            "description": str(row["description"]),
            "price": float(row["price"]),
            "condition_level": str(row["condition_level"]),
            "status": str(row.get("status", "ON_SALE")),
            "view_count": int(row["view_count"]),
            "favorite_count": int(row["favorite_count"]),
            "message_count": int(row["message_count"]),
            "created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    return candidates


def build_eval_users(behaviors: pd.DataFrame) -> list[dict]:
    """留出法：每个用户最近一条正向行为作为 holdout，之前的行为作为历史。"""
    pos = behaviors[behaviors["event_type"].isin(["CLICK", "VIEW", "FAVORITE", "MESSAGE"])].copy()
    pos = pos[pos["product_id"].notna() & (pos["product_id"].astype(str) != "")]
    pos["product_id"] = pos["product_id"].astype(int)
    pos = pos.sort_values(["user_id", "hours_ago"], ascending=[True, True])  # hours_ago 小 = 更近
    users: list[dict] = []
    for uid, group in pos.groupby("user_id"):
        group = group.drop_duplicates(subset="product_id", keep="first")  # 同一商品取最近一次
        group = group.sort_values("hours_ago", ascending=True)
        if len(group) < 3:
            continue
        holdout_row = group.iloc[0]
        holdout_pid = int(holdout_row["product_id"])
        history_df = group.iloc[1:]
        if (history_df["product_id"].astype(int) == holdout_pid).any():
            continue
        history = [
            {"product_id": int(r["product_id"]), "event_type": str(r["event_type"]), "hours_ago": float(r["hours_ago"])}
            for _, r in history_df.iterrows()
        ]
        # 仅保留「在 holdout 之前发生」的历史：hours_ago 更大
        history = [h for h in history if h["hours_ago"] > float(holdout_row["hours_ago"])]
        if len(history) < 2:
            continue
        users.append({"user_id": int(uid), "holdout": holdout_pid, "history": history})
    return users


def heat_score(c: dict) -> float:
    return math.log1p(float(c["view_count"])) + 3.0 * float(c["favorite_count"]) + 4.0 * float(c["message_count"])


def recommend_random(candidates: list[dict], rng: np.random.Generator) -> list[int]:
    ids = [c["id"] for c in candidates]
    picked = rng.choice(len(ids), size=min(TOP_K_REC, len(ids)), replace=False)
    return [ids[int(i)] for i in picked]


def recommend_hot(candidates: list[dict]) -> list[int]:
    ranked = sorted(candidates, key=lambda c: (-heat_score(c), c["id"]))
    return [c["id"] for c in ranked[:TOP_K_REC]]


def recommend_latest(candidates: list[dict]) -> list[int]:
    ranked = sorted(candidates, key=lambda c: (c["created_at"],), reverse=True)
    return [c["id"] for c in ranked[:TOP_K_REC]]


def recommend_personalized(rec: Recommender, user: dict, candidates: list[dict]) -> list[int]:
    res = rec.recommend(
        scene="home",
        user_id=user["user_id"],
        user_history=user["history"],
        candidate_products=candidates,
        limit=TOP_K_REC,
    )
    return [int(item["product_id"]) for item in res.get("items", [])]


def rec_metrics_for_ranked(ranked: list[int], holdout: int, k: int = TOP_K_REC) -> dict[str, float]:
    top = ranked[:k]
    hit_rank = None
    for rank, pid in enumerate(top, start=1):
        if pid == holdout:
            hit_rank = rank
            break
    return {
        "precision": (1.0 if hit_rank else 0.0) / k,
        "recall": 1.0 if hit_rank else 0.0,
        "ndcg": (1.0 / math.log2(hit_rank + 1)) if hit_rank else 0.0,
        "hit": 1.0 if hit_rank else 0.0,
    }


def evaluate_recommend(
    users: list[dict],
    candidates: list[dict],
    encoder: MockClipEncoder,
    store: VectorStore,
    settings: Settings,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict, Recommender]:
    recommender = Recommender(encoder, store, settings)
    rng = np.random.default_rng(seed)
    systems: dict[str, list[list[int]]] = {"随机推荐（基线）": [], "热门推荐（基线）": [], "最新发布（基线）": [], "多路加权推荐（本文）": []}
    for user in users:
        systems["随机推荐（基线）"].append(recommend_random(candidates, rng))
        systems["热门推荐（基线）"].append(recommend_hot(candidates))
        systems["最新发布（基线）"].append(recommend_latest(candidates))
        systems["多路加权推荐（本文）"].append(recommend_personalized(recommender, user, candidates))

    catalog_size = len(candidates)
    rows: list[dict] = []
    detailed: dict[str, dict] = {}
    for sys_name, rec_lists in systems.items():
        metrics = [rec_metrics_for_ranked(ranked, u["holdout"], TOP_K_REC) for ranked, u in zip(rec_lists, users)]
        avg = {k: float(np.mean([m[k] for m in metrics])) for k in metrics[0]}
        all_rec = {pid for ranked in rec_lists for pid in ranked}
        coverage = len(all_rec) / max(catalog_size, 1)
        rows.append({
            "system": sys_name,
            "eval_users": len(users),
            "K": TOP_K_REC,
            "Precision@K": round(avg["precision"], 4),
            "Recall@K": round(avg["recall"], 4),
            "NDCG@K": round(avg["ndcg"], 4),
            "HitRate@K": round(avg["hit"], 4),
            "Coverage": round(coverage, 4),
        })
        detailed[sys_name] = {**avg, "coverage": coverage}
    return pd.DataFrame(rows), detailed, recommender


def plot_recommend(summary: pd.DataFrame) -> None:
    plt = setup_matplotlib()
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), dpi=150, gridspec_kw={"width_ratios": [1.55, 1]})
    systems = summary["system"].tolist()
    colors = ["#cbd5d0", "#94a3b8", "#f59e0b", "#0f8a68"]

    metrics = ["Recall@K", "NDCG@K", "Precision@K"]
    x = np.arange(len(metrics))
    width = 0.2
    for i, sys_name in enumerate(systems):
        row = summary[summary["system"] == sys_name].iloc[0]
        vals = [float(row[m]) for m in metrics]
        bars = axes[0].bar(x + (i - 1.5) * width, vals, width, label=sys_name, color=colors[i], edgecolor="white")
        for bar, v in zip(bars, vals):
            axes[0].text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.3f}", ha="center", fontsize=7.2, rotation=90, va="bottom")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(metrics, fontsize=10)
    axes[0].set_ylim(0, 1.18)
    axes[0].set_ylabel("指标值")
    axes[0].set_title("Top-8 推荐准确性对比", fontsize=12, fontweight="bold", color="#0f2a22")
    axes[0].legend(frameon=False, fontsize=7.8, loc="upper right", ncol=1)
    axes[0].spines[["top", "right"]].set_visible(False)
    axes[0].grid(axis="y", linestyle=":", alpha=0.45)

    cov = summary["Coverage"].tolist()
    bars2 = axes[1].bar(range(len(systems)), [v * 100 for v in cov], color=colors, edgecolor="white", width=0.62)
    axes[1].set_xticks(range(len(systems)))
    axes[1].set_xticklabels([s.replace("（", "\n（") for s in systems], fontsize=8)
    axes[1].set_ylim(0, 125)
    axes[1].set_ylabel("目录覆盖率（%）")
    axes[1].set_title("推荐目录覆盖率", fontsize=12, fontweight="bold", color="#0f2a22")
    for bar, v in zip(bars2, cov):
        axes[1].text(bar.get_x() + bar.get_width() / 2, v * 100 + 2.5, f"{v * 100:.1f}%", ha="center", fontsize=8.5)
    axes[1].spines[["top", "right"]].set_visible(False)
    axes[1].grid(axis="y", linestyle=":", alpha=0.45)

    fig.suptitle("推荐算法离线评估：基线 vs 多路加权推荐", fontsize=13.5, fontweight="bold", color="#0f2a22")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "recommend_comparison.png", bbox_inches="tight")
    plt.close(fig)


def evaluate_weight_sensitivity(
    users: list[dict], candidates: list[dict], encoder: MockClipEncoder, store: VectorStore, base_settings: Settings
) -> pd.DataFrame:
    weights = [0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50]
    rows: list[dict] = []
    for w in weights:
        s = base_settings.model_copy(update={"rec_w_interest": float(w)})
        rec = Recommender(encoder, store, s)
        recalls, ndcgs = [], []
        for user in users:
            ranked = recommend_personalized(rec, user, candidates)
            m = rec_metrics_for_ranked(ranked, user["holdout"], TOP_K_REC)
            recalls.append(m["recall"])
            ndcgs.append(m["ndcg"])
        rows.append({"rec_w_interest": w, "Recall@8": round(float(np.mean(recalls)), 4), "NDCG@8": round(float(np.mean(ndcgs)), 4)})
    return pd.DataFrame(rows)


def plot_weight_sensitivity(df: pd.DataFrame, base_w: float) -> None:
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=150)
    ax.plot(df["rec_w_interest"], df["NDCG@8"], marker="o", linewidth=2.2, color="#0f8a68", label="NDCG@8")
    ax.plot(df["rec_w_interest"], df["Recall@8"], marker="s", linewidth=2.0, color="#f59e0b", label="Recall@8")
    ax.axvline(base_w, color="#94a3b8", linestyle="--", linewidth=1.2)
    ax.text(base_w + 0.008, ax.get_ylim()[0] + 0.02, f"默认权重 {base_w}", fontsize=8.5, color="#475569")
    ax.set_xlabel("用户兴趣向量权重 rec_w_interest")
    ax.set_ylabel("指标值")
    ax.set_title("兴趣向量权重敏感性分析（Top-8）", fontsize=12.5, fontweight="bold", color="#0f2a22")
    ax.legend(frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "weight_sensitivity.png", bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    if not CLEAN_CSV.exists():
        raise SystemExit(f"未找到 {CLEAN_CSV}，请先运行 data/clean_dataset.py")
    if not BEHAVIOR_CSV.exists():
        raise SystemExit(f"未找到 {BEHAVIOR_CSV}，请先运行 data/generate_mock_behaviors.py")

    products = pd.read_csv(CLEAN_CSV)
    behaviors = pd.read_csv(BEHAVIOR_CSV)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    settings = Settings()
    encoder = MockClipEncoder(dim=settings.embedding_dim)
    tmp_dir = Path(tempfile.mkdtemp(prefix="eval_vectors_"))
    try:
        store = build_vector_store(products, encoder, settings, tmp_dir)

        # ---------- 1. 检索评估 ----------
        print("== 一、跨模态检索离线评估（向量语义检索 vs 关键词基线）")
        retrieval_summary, retrieval_detail = evaluate_retrieval(products, encoder, store)
        retrieval_summary.to_csv(OUTPUT_DIR / "retrieval_comparison.csv", index=False, encoding="utf-8-sig")
        pd.DataFrame(retrieval_detail["per_query"]).to_csv(OUTPUT_DIR / "retrieval_per_query.csv", index=False, encoding="utf-8-sig")
        plot_retrieval(retrieval_summary, retrieval_detail["summary"])
        print(retrieval_summary.to_string(index=False))

        # ---------- 2. 推荐评估 ----------
        print("\n== 二、推荐算法离线评估（模拟行为留出法）")
        anchor = datetime.now(timezone.utc)
        candidates = build_candidates(products, anchor)
        eval_users = build_eval_users(behaviors)
        if not eval_users:
            raise SystemExit("可用评估用户为 0，请检查 mock_behaviors.csv")
        print(f"参与评估的模拟用户：{len(eval_users)} 人（每人留出最近 1 条正向行为，历史行为 >= 2 条）")

        rec_summary, rec_detail, _ = evaluate_recommend(eval_users, candidates, encoder, store, settings)
        rec_summary.to_csv(OUTPUT_DIR / "recommend_comparison.csv", index=False, encoding="utf-8-sig")
        plot_recommend(rec_summary)
        print(rec_summary.to_string(index=False))

        # ---------- 3. 权重敏感性 ----------
        print("\n== 三、兴趣向量权重敏感性分析")
        sens_df = evaluate_weight_sensitivity(eval_users, candidates, encoder, store, settings)
        sens_df.to_csv(OUTPUT_DIR / "weight_sensitivity.csv", index=False, encoding="utf-8-sig")
        plot_weight_sensitivity(sens_df, float(settings.rec_w_interest))
        print(sens_df.to_string(index=False))

        best_row = sens_df.loc[sens_df["NDCG@8"].idxmax()]
        metrics = {
            "retrieval": {
                "queries": len(RETRIEVAL_QRELS),
                "summary": retrieval_detail["summary"],
            },
            "recommendation": {
                "eval_users": len(eval_users),
                "K": TOP_K_REC,
                "catalog_size": len(candidates),
                "summary": rec_detail,
            },
            "weight_sensitivity": {
                "default_w_interest": float(settings.rec_w_interest),
                "best_w_interest_by_ndcg": float(best_row["rec_w_interest"]),
                "best_ndcg@8": float(best_row["NDCG@8"]),
                "table": sens_df.to_dict(orient="records"),
            },
        }
        (OUTPUT_DIR / "experiment_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    print("\n已输出到 data/outputs/：")
    for name in ["retrieval_comparison.csv", "retrieval_per_query.csv", "retrieval_comparison.png",
                 "recommend_comparison.csv", "recommend_comparison.png",
                 "weight_sensitivity.csv", "weight_sensitivity.png", "experiment_metrics.json"]:
        print("  -", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())