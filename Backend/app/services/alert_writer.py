"""Penulis batch alert/flow ke DB: antrean bounded, SATU thread penulis, flush tiap 200 baris atau 1 dtk.

- `put()` async: antrean penuh = BACKPRESSURE (await sampai ada tempat), replay melambat, TIDAK drop.
- Satu thread (ThreadPoolExecutor(1)) menulis tiap batch dalam satu transaksi BEGIN IMMEDIATE, bersama penghitung
  (alert_seq, flow_seq, writer_dropped) dan pemangkasan retensi. Event loop tidak pernah melakukan I/O DB.
- `stop()` menguras antrean + flush terakhir (timeout); pemanggil lalu checkpoint WAL sebelum close_db().
  Baris yang gagal ditulis/terpotong dihitung di counter `writer_dropped` + log WARNING.
- Jam disuntik (`clock`) agar test flush-berdasarkan-waktu tanpa sleep.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import insert, update
from sqlalchemy.orm import Session

from app.db import counters
from app.db.models import Alert, Flow
from app.db.session import get_session_factory
from app.services import traffic
from app.services.alert_repo import AlertRecord
from app.services.replay_resume import CURSOR
from app.services.retention import prune_alerts

logger = logging.getLogger("idsylox.alerts.writer")
BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
BATCH_SIZE = 200
FLUSH_INTERVAL = 1.0
QUEUE_MAX = 2000
STOP_TIMEOUT = 5.0
POLL = 0.05  # granularitas pemeriksaan batas waktu (jam disuntik pada test)
SessionFactory = Callable[[], Session]
Clock = Callable[[], float]
Incidents = Callable[[], Iterable[dict[str, Any]]]


class AlertWriter:
    def __init__(
        self,
        *,
        session_factory: SessionFactory | None = None,
        batch_size: int = BATCH_SIZE,
        interval: float = FLUSH_INTERVAL,
        queue_max: int = QUEUE_MAX,
        retention_days: int = 0,
        max_rows: int = 0,
        incidents: Incidents | None = None,
        on_pruned: Callable[[list[str]], None] | None = None,
        clock: Clock = time.monotonic,
    ) -> None:
        self._sf = session_factory or (lambda: get_session_factory()())
        self.batch_size, self.interval = batch_size, interval
        self._queue: asyncio.Queue[AlertRecord] = asyncio.Queue(maxsize=queue_max)
        self._retention_days, self._max_rows = retention_days, max_rows
        self._incidents = incidents
        self._on_pruned = on_pruned
        self._clock = clock
        self._pool = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="alert-writer"
        )
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._flushing = 0
        self._write_lock = (
            asyncio.Lock()
        )  # satu penulisan pada satu waktu; juga penanda 'sedang menulis'
        self._pending: list[AlertRecord] = []
        self._first_at: float | None = None
        self.written = 0
        self.flushed_cursor: int | None = None
        self.dropped = 0
        self.flushes = 0
        self.last_error: str | None = None

    # ---- produsen ----------------------------------------------------------------------------------
    async def put(self, record: AlertRecord) -> None:
        """Backpressure: menunggu bila antrean penuh (tidak membuang)."""
        await self._queue.put(record)

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="alert-writer")

    @property
    def queued(self) -> int:
        return self._queue.qsize() + len(self._pending)

    # ---- konsumen ----------------------------------------------------------------------------------
    def _due(self) -> bool:
        if not self._pending:
            return False
        if len(self._pending) >= self.batch_size:
            return True
        return (
            self._first_at is not None
            and self._clock() - self._first_at >= self.interval
        )

    def _take(self) -> None:
        while len(self._pending) < self.batch_size:
            try:
                rec = self._queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            if not self._pending:
                self._first_at = self._clock()
            self._pending.append(rec)

    def _wait(self) -> float | None:
        if self._first_at is None:
            return (
                None  # tidak ada yang tertunda: tunggu baris pertama tanpa batas waktu
            )
        return max(0.01, min(POLL, self.interval - (self._clock() - self._first_at)))

    async def _run(self) -> None:
        while not self._stopping:
            self._take()
            if self._due():
                await self.flush_now()
                continue
            try:  # tunggu baris baru, tetapi bangun cukup sering untuk memeriksa batas waktu
                rec = await asyncio.wait_for(self._queue.get(), timeout=self._wait())
            except TimeoutError:
                continue
            if not self._pending:
                self._first_at = self._clock()
            self._pending.append(rec)

    @property
    def has_pending(self) -> bool:
        """Ada baris di antrean/tertunda, atau penulisan sedang berjalan."""
        return self.queued > 0 or self._write_lock.locked()

    async def flush_if_pending(self) -> int:
        """Flush paksa HANYA bila ada yang menunggu. Antrean kosong = tidak melakukan apa pun (hanya menunggu
        penulisan yang sedang berjalan agar hasil query konsisten). Dipakai endpoint yang dipanggil pengguna;
        feeder WS/dashboard berkala TIDAK memaksa flush (keterlambatan <= 1 dtk dapat diterima)."""
        if self.queued == 0:
            if self._write_lock.locked():
                async with self._write_lock:
                    pass
            return 0
        return await self.flush_now()

    async def flush_now(self) -> int:
        """Tulis semua yang tertunda (juga isi antrean) sekarang. Mengembalikan jumlah baris yang ditulis."""
        total = 0
        self._flushing += 1
        try:
            while True:
                self._take()
                if not self._pending:
                    return total
                batch, self._pending, self._first_at = self._pending, [], None
                total += await self._write_async(batch)
        finally:
            self._flushing -= 1

    async def _write_async(self, batch: list[AlertRecord]) -> int:
        async with self._write_lock:
            return await self._write_locked(batch)

    async def _write_locked(self, batch: list[AlertRecord]) -> int:
        loop = asyncio.get_running_loop()
        try:
            n, pruned = await loop.run_in_executor(self._pool, self._write_batch, batch)
        except Exception as exc:  # noqa: BLE001 - kegagalan apa pun: hitung dropped, jangan jatuhkan konsumen
            self.dropped += len(batch)
            self.last_error = type(exc).__name__
            logger.warning(
                "flush alert gagal (%s): %d baris dibuang dan dihitung",
                type(exc).__name__,
                len(batch),
            )
            await loop.run_in_executor(self._pool, self._count_dropped, len(batch))
            return 0
        self.written += n
        self.flushes += 1
        if pruned and self._on_pruned is not None:
            self._on_pruned(pruned)
        return n

    # ---- thread penulis ----------------------------------------------------------------------------
    def _write_batch(self, batch: list[AlertRecord]) -> tuple[int, list[str]]:
        flows = [r.flow for r in batch if r.flow is not None]
        alerts = [r.alert for r in batch if r.alert is not None]
        events = [r.traffic for r in batch if r.traffic is not None]
        cursors = [r.cursor for r in batch if r.cursor is not None]
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            if flows:
                s.execute(insert(Flow), flows)
                s.execute(insert(Alert), alerts)
                counters.set_max(s, "alert_seq", max(r.alert_n for r in batch))
                counters.set_max(s, "flow_seq", max(r.flow_n for r in batch))
            traffic.upsert(s, events)  # agregat per menit: batch yang SAMA dengan alert
            traffic.prune(s, datetime.now(UTC))
            if (
                cursors
            ):  # posisi hanya maju bersama data yang baru saja ter-flush (atomik)
                counters.set_value(s, CURSOR, max(cursors))
            s.commit()
        if cursors:
            self.flushed_cursor = max(cursors)
        pruned: list[str] = []
        if self._retention_days or self._max_rows:
            incidents = list(self._incidents()) if self._incidents else None
            pruned = prune_alerts(
                self._sf,
                retention_days=self._retention_days,
                max_rows=self._max_rows,
                incidents=incidents,
            )
        return len(batch), pruned

    def _count_dropped(self, n: int) -> None:
        try:
            with self._sf() as s:
                s.connection(execution_options=BEGIN_IMMEDIATE)
                counters.add(s, "writer_dropped", n)
                s.commit()
        except Exception:
            logger.warning("counter writer_dropped gagal ditulis", exc_info=True)

    def update_status(self, alert_id: str, status: str, user_id: str | None) -> bool:
        """Status alert -> DB (status, status_updated_by, updated_at). Dijalankan di thread penulis."""
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            res = s.execute(
                update(Alert)
                .where(Alert.id == alert_id)
                .values(
                    status=status,
                    status_updated_by=user_id,
                    updated_at=datetime.now(UTC),
                )
            )
            s.commit()
            return bool(res.rowcount)

    async def set_status(self, alert_id: str, status: str, user_id: str | None) -> bool:
        await (
            self.flush_if_pending()
        )  # baris alert harus sudah ada di DB (hanya bila masih tertunda)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            self._pool, self.update_status, alert_id, status, user_id
        )

    # ---- siklus hidup ------------------------------------------------------------------------------
    async def stop(self, timeout: float = STOP_TIMEOUT) -> None:
        """Hentikan konsumen, kuras antrean, flush terakhir. Sisa yang terpotong timeout dihitung dropped."""
        self._stopping = True
        if self._task is not None:
            while self._flushing:  # jangan membatalkan konsumen di tengah flush (baris bisa hilang dari hitungan)
                await asyncio.sleep(0.01)
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        try:
            await asyncio.wait_for(self.flush_now(), timeout)
        except TimeoutError:
            left = self.queued
            self.dropped += left
            logger.warning(
                "stop: timeout, %d baris tidak sempat ditulis (dihitung dropped)", left
            )
            self._pool.submit(self._count_dropped, left).result(5)
        self._pool.shutdown(wait=True)
