"""后台任务：向量增量同步 + 启动时补齐缺失向量。"""
from __future__ import annotations

import logging
import threading
import time

from sqlalchemy import desc

from .ai_client import AiClient, safe_vector_upsert
from .db import session_scope
from .models import Product

log = logging.getLogger("backend.sync")


class VectorSyncWorker:
    """周期扫描 vector_synced=False 且 ON_SALE 的商品，重试写入向量库。"""

    def __init__(self, settings, ai_client: AiClient, session_factory):
        self.settings = settings
        self.ai = ai_client
        self.session_factory = session_factory
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._wake = threading.Event()
        self.last_result: dict | None = None

    def start(self) -> None:
        if self.ai.enabled and self.settings.vector_sync_interval > 0:
            self._thread = threading.Thread(target=self._run, name="vector-sync", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        interval = max(3.0, float(self.settings.vector_sync_interval))
        while not self._stop.is_set():
            try:
                self._sync_once()
            except Exception as e:  # noqa: BLE001
                log.warning("vector sync loop error: %s", e)
            self._wake.wait(timeout=interval)
            self._wake.clear()

    def _sync_once(self) -> dict:
        factory = self.session_factory
        synced = 0
        with session_scope(factory) as db:
            pending = (
                db.query(Product)
                .filter(Product.vector_synced.is_(False), Product.status == "ON_SALE")
                .order_by(desc(Product.created_at))
                .limit(200)
                .all()
            )
            ids = [p.id for p in pending]
            if not pending:
                self.last_result = {"pending": 0, "synced": 0, "at": time.time()}
                return self.last_result
            for p in pending:
                if safe_vector_upsert(self.ai, p):
                    p.vector_synced = True
                    synced += 1
        self.last_result = {"pending": len(ids), "synced": synced, "at": time.time()}
        if synced:
            log.info("vector sync: synced %s/%s pending products", synced, len(ids))
        return self.last_result


# 进程内单例，便于测试时注入/唤醒
_worker: VectorSyncWorker | None = None
_lock = threading.Lock()


def set_worker(worker: VectorSyncWorker | None) -> None:
    global _worker
    with _lock:
        _worker = worker


def wake_worker() -> None:
    w = _worker
    if w is not None:
        w.wake()
