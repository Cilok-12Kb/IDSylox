"""Distribusi event live (WebSocket) dan feeder replay (task latar belakang)."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from app.ml.pipeline import InferencePipeline
from app.mocks import views
from app.services.model_info import build_model_info
from app.services.replay_source import ReplayData
from app.services.replay_store import ReplayStore

logger = logging.getLogger("idsylox.live")
PREFILL = 60  # flow awal (satu batch) supaya dashboard tidak kosong saat start


class LiveHub:
    """Pub/sub sederhana: satu Queue per klien WebSocket. Klien lambat kehilangan event tertua."""

    def __init__(self) -> None:
        self._subs: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=50)
        self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subs.discard(q)

    def publish(self, payload: dict[str, Any]) -> None:
        for q in self._subs:
            if q.full():
                q.get_nowait()
            q.put_nowait(payload)

    @property
    def size(self) -> int:
        return len(self._subs)


class ReplayFeeder:
    """Memutar flow CSV satu per satu (berulang) lewat pipeline ASLI."""

    def __init__(
        self,
        store: ReplayStore,
        data: ReplayData,
        pipeline: InferencePipeline,
        hub: LiveHub,
        interval_sec: float,
    ) -> None:
        self.store, self.data, self.pipeline, self.hub = store, data, pipeline, hub
        self.interval = interval_sec
        self.cursor = 0

    def _next_index(self) -> int:
        i = self.cursor % len(self.data.rows)
        self.cursor += 1
        return i

    async def prefill(self, n: int = PREFILL) -> None:
        """Isi awal: n flow berikutnya, satu batch inferensi, timestamp mundur sejauh interval."""
        n = min(n, len(self.data.rows))
        idx = [self._next_index() for _ in range(n)]
        result = await self.pipeline.apredict_flows([self.data.rows[i] for i in idx])
        now = datetime.now(UTC)
        for k, (i, pred) in enumerate(zip(idx, result.predictions, strict=True)):
            ts = now - timedelta(seconds=self.interval * (n - k))
            self.store.ingest(self.data.rows[i], self.data.labels[i], pred, ts)
        await self.store.drain()
        logger.info("replay prefill: %d flow, %d alert", n, len(self.store.alerts))

    async def step(self) -> dict[str, Any]:
        i = self._next_index()
        result = await self.pipeline.apredict_flows([self.data.rows[i]])
        flow, alert = self.store.ingest(
            self.data.rows[i], self.data.labels[i], result.predictions[0]
        )
        with self.store.lock:
            data = views.dashboard(self.store, build_model_info())
        payload = {"flow": flow, "alert": alert, "data": data}
        self.hub.publish(payload)
        await (
            self.store.drain()
        )  # antrean writer penuh -> menunggu di sini = replay melambat (tanpa drop)
        return payload

    async def run(self) -> None:
        logger.info(
            "replay mulai: interval=%.1fs file=%s", self.interval, self.data.path.name
        )
        try:
            while True:
                await asyncio.sleep(self.interval)
                try:
                    await self.step()
                except Exception:
                    logger.exception("replay: gagal memproses flow (dilewati)")
        except asyncio.CancelledError:
            logger.info("replay dihentikan")
            raise
