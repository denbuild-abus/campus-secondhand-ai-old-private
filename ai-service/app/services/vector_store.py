"""向量存储：默认 NumPy 暴力内积检索（向量已 L2 归一化，内积 = 余弦相似度），
若环境安装了 faiss 则自动改用 faiss.IndexFlatIP；支持本地持久化与增删改查。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

try:  # 可选依赖
    import faiss  # type: ignore

    HAS_FAISS = True
except Exception:  # pragma: no cover
    faiss = None
    HAS_FAISS = False


class VectorStore:
    """商品向量库：每个商品保存 image / text / fusion 三个 512 维归一化向量与元数据。"""

    def __init__(self, dim: int = 512, storage_dir: str = "./storage"):
        self.dim = dim
        self.dir = Path(storage_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._ids: list[int] = []
        self._image: np.ndarray = np.zeros((0, dim), dtype=np.float32)
        self._text: np.ndarray = np.zeros((0, dim), dtype=np.float32)
        self._fusion: np.ndarray = np.zeros((0, dim), dtype=np.float32)
        self._meta: dict[int, dict[str, Any]] = {}
        self._index = None
        self._load()

    # ------------------------------------------------------------------ io
    @property
    def _npz_path(self) -> Path:
        return self.dir / "vectors.npz"

    @property
    def _meta_path(self) -> Path:
        return self.dir / "meta.json"

    def _load(self):
        if self._npz_path.exists() and self._meta_path.exists():
            try:
                data = np.load(self._npz_path)
                self._ids = [int(x) for x in data["ids"].tolist()]
                self._image = data["image"].astype(np.float32)
                self._text = data["text"].astype(np.float32)
                self._fusion = data["fusion"].astype(np.float32)
                meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
                self._meta = {int(k): v for k, v in meta.items()}
                self._rebuild_index()
            except Exception:
                self._reset()

    def _reset(self):
        self._ids = []
        self._image = np.zeros((0, self.dim), dtype=np.float32)
        self._text = np.zeros((0, self.dim), dtype=np.float32)
        self._fusion = np.zeros((0, self.dim), dtype=np.float32)
        self._meta = {}
        self._index = None

    def _rebuild_index(self):
        if HAS_FAISS and len(self._ids) > 0:
            index = faiss.IndexFlatIP(self.dim)
            index.add(self._fusion.astype(np.float32))
            self._index = index
        else:
            self._index = None

    def _save(self):
        tmp_npz = self._npz_path.with_suffix(".tmp.npz")
        np.savez(
            tmp_npz,
            ids=np.asarray(self._ids, dtype=np.int64),
            image=self._image,
            text=self._text,
            fusion=self._fusion,
        )
        os.replace(tmp_npz, self._npz_path)
        tmp_meta = self._meta_path.with_suffix(".tmp")
        tmp_meta.write_text(
            json.dumps({str(k): v for k, v in self._meta.items()}, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(tmp_meta, self._meta_path)

    # -------------------------------------------------------------- mutate
    def count(self) -> int:
        with self._lock:
            return len(self._ids)

    def list_ids(self) -> list[int]:
        with self._lock:
            return list(self._ids)

    def get(self, product_id: int) -> dict[str, Any] | None:
        with self._lock:
            if product_id not in self._meta:
                return None
            i = self._ids.index(product_id)
            return {
                "product_id": product_id,
                "image": self._image[i].copy(),
                "text": self._text[i].copy(),
                "fusion": self._fusion[i].copy(),
                "meta": dict(self._meta[product_id]),
            }

    def upsert(
        self,
        product_id: int,
        image_vec: np.ndarray,
        text_vec: np.ndarray,
        meta: dict[str, Any],
        fusion_vec: np.ndarray | None = None,
    ) -> None:
        with self._lock:
            image_vec = np.asarray(image_vec, dtype=np.float32).reshape(-1)[: self.dim]
            text_vec = np.asarray(text_vec, dtype=np.float32).reshape(-1)[: self.dim]
            if fusion_vec is None:
                raise ValueError("fusion_vec is required")
            fusion_vec = np.asarray(fusion_vec, dtype=np.float32).reshape(-1)[: self.dim]
            if product_id in self._meta:
                i = self._ids.index(product_id)
                self._image[i] = image_vec
                self._text[i] = text_vec
                self._fusion[i] = fusion_vec
                self._meta[product_id] = dict(meta)
            else:
                self._ids.append(int(product_id))
                self._image = np.vstack([self._image, image_vec[None, :]])
                self._text = np.vstack([self._text, text_vec[None, :]])
                self._fusion = np.vstack([self._fusion, fusion_vec[None, :]])
                self._meta[int(product_id)] = dict(meta)
            self._rebuild_index()
            self._save()

    def update_meta(self, product_id: int, meta: dict[str, Any]) -> bool:
        with self._lock:
            if product_id not in self._meta:
                return False
            self._meta[product_id].update(meta)
            self._save()
            return True

    def delete(self, product_id: int) -> bool:
        with self._lock:
            if product_id not in self._meta:
                return False
            i = self._ids.index(product_id)
            del self._ids[i]
            self._image = np.delete(self._image, i, axis=0)
            self._text = np.delete(self._text, i, axis=0)
            self._fusion = np.delete(self._fusion, i, axis=0)
            self._meta.pop(product_id, None)
            self._rebuild_index()
            self._save()
            return True

    # -------------------------------------------------------------- search
    @staticmethod
    def _pass_filter(meta: dict[str, Any], filters: dict[str, Any] | None) -> bool:
        filters = filters or {}
        if meta.get("status", "ON_SALE") != "ON_SALE":
            return False
        if filters.get("category_id") not in (None, "", 0):
            if int(meta.get("category_id") or 0) != int(filters["category_id"]):
                return False
        if filters.get("min_price") not in (None, ""):
            if float(meta.get("price") or 0) < float(filters["min_price"]):
                return False
        if filters.get("max_price") not in (None, ""):
            if float(meta.get("price") or 0) > float(filters["max_price"]):
                return False
        conds = filters.get("condition_levels") or filters.get("condition_level")
        if conds:
            if isinstance(conds, str):
                conds = [c.strip() for c in conds.split(",") if c.strip()]
            if meta.get("condition_level") not in conds:
                return False
        return True

    def search(
        self,
        query_vec: np.ndarray,
        top_k: int = 10,
        filters: dict[str, Any] | None = None,
        target: str = "fusion",
        exclude_ids: set[int] | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            n = len(self._ids)
            if n == 0:
                return []
            q = np.asarray(query_vec, dtype=np.float32).reshape(-1)[: self.dim]
            qn = float(np.linalg.norm(q))
            if qn == 0:
                return []
            q = q / qn
            matrix = {"image": self._image, "text": self._text, "fusion": self._fusion}.get(target, self._fusion)
            if target == "fusion" and self._index is not None and not filters and not exclude_ids:
                k = min(top_k, n)
                scores, idxs = self._index.search(q[None, :], k)
                pairs = list(zip(idxs[0].tolist(), scores[0].tolist()))
            else:
                scores_all = matrix @ q
                pairs = list(enumerate(scores_all.tolist()))
                pairs.sort(key=lambda x: -x[1])
            exclude_ids = exclude_ids or set()
            out: list[dict[str, Any]] = []
            for i, score in pairs:
                if i < 0 or i >= n:
                    continue
                pid = self._ids[i]
                if pid in exclude_ids:
                    continue
                meta = self._meta[pid]
                if not self._pass_filter(meta, filters):
                    continue
                out.append({"product_id": pid, "score": round(float(score), 6), "meta": dict(meta)})
                if len(out) >= top_k:
                    break
            return out

    def fusion_vector(self, product_id: int) -> np.ndarray | None:
        with self._lock:
            if product_id not in self._meta:
                return None
            return self._fusion[self._ids.index(product_id)].copy()

    def text_vector(self, product_id: int) -> np.ndarray | None:
        with self._lock:
            if product_id not in self._meta:
                return None
            return self._text[self._ids.index(product_id)].copy()

    def image_vector(self, product_id: int) -> np.ndarray | None:
        with self._lock:
            if product_id not in self._meta:
                return None
            return self._image[self._ids.index(product_id)].copy()

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "count": len(self._ids),
                "dim": self.dim,
                "backend": "faiss" if self._index is not None else "numpy",
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
