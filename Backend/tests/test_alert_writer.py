"""B4.4a: AlertWriter: flush oleh ukuran & waktu (jam disuntik), backpressure tanpa drop, shutdown, gagal."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.services.alert_writer import AlertWriter
from tests.b44_helpers import Tick, count, make_record, sf_of
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "w.db")
    yield e
    e.dispose()


def writer(engine: Engine, **kw: object) -> AlertWriter:
    return AlertWriter(session_factory=sf_of(engine), **kw)  # type: ignore[arg-type]


async def settle(w: AlertWriter, want: int, tries: int = 400) -> None:
    for _ in range(tries):
        if w.written >= want:
            return
        await asyncio.sleep(0.01)


def test_flush_by_size_without_waiting_for_the_timer(engine: Engine) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=5, interval=3600.0, clock=Tick())
        w.start()
        for n in range(1, 5):
            await w.put(make_record(n))
        await asyncio.sleep(0.2)
        assert count(engine, "alerts") == 0  # 4 < 5 dan timer belum jatuh tempo
        await w.put(make_record(5))
        await settle(w, 5)
        assert count(engine, "alerts") == 5 and w.flushes == 1
        await w.stop()

    asyncio.run(go())


def test_flush_by_time_with_injected_clock(engine: Engine) -> None:
    async def go() -> None:
        clk = Tick()
        w = writer(engine, batch_size=200, interval=1.0, clock=clk)
        w.start()
        await w.put(make_record(1))
        await asyncio.sleep(0.2)
        assert count(engine, "alerts") == 0  # < 1 dtk berlalu
        clk.advance(0.99)
        await asyncio.sleep(0.2)
        assert count(engine, "alerts") == 0
        clk.advance(0.02)  # genap 1 detik
        await settle(w, 1)
        assert count(engine, "alerts") == 1 and count(engine, "flows") == 1
        await w.stop()

    asyncio.run(go())


def test_backpressure_blocks_the_producer_and_nothing_is_dropped(
    engine: Engine,
) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=1000, interval=3600.0, queue_max=3, clock=Tick())
        # konsumen BELUM jalan: antrean (3) penuh -> produsen ke-4 harus menunggu (bukan membuang)
        for n in range(1, 4):
            await w.put(make_record(n))
        blocked = asyncio.create_task(w.put(make_record(4)))
        await asyncio.sleep(0.1)
        assert not blocked.done() and w.dropped == 0
        w.start()  # konsumen mulai menguras -> produsen lanjut
        await asyncio.wait_for(blocked, 2)
        await w.stop()
        assert count(engine, "alerts") == 4 and w.dropped == 0

    asyncio.run(go())


def test_many_rows_all_arrive(engine: Engine) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=50, interval=0.05, queue_max=10)
        w.start()
        for n in range(1, 301):
            await w.put(make_record(n))
        await w.stop()
        assert (w.written, w.dropped) == (300, 0)
        assert count(engine, "alerts") == count(engine, "flows") == 300
        assert w.flushes >= 6

    asyncio.run(go())


def test_shutdown_flushes_pending_rows(engine: Engine) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=1000, interval=3600.0, clock=Tick())
        w.start()
        for n in range(1, 8):
            await w.put(make_record(n))
        assert count(engine, "alerts") == 0  # belum ada flush
        await w.stop()
        assert count(engine, "alerts") == 7 and w.dropped == 0

    asyncio.run(go())


def test_failed_batch_is_counted_as_dropped_with_warning(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=2, interval=3600.0, clock=Tick())
        w.start()
        await w.put(make_record(1))
        await w.put(make_record(1))  # PK ganda -> batch gagal
        await asyncio.sleep(0.3)
        await w.stop()
        assert w.dropped == 2 and w.written == 0

    caplog.set_level("WARNING", logger="idsylox.alerts.writer")
    asyncio.run(go())
    assert any("dibuang dan dihitung" in m for m in caplog.messages)
    with engine.connect() as c:
        q = text("SELECT value FROM counters WHERE name='writer_dropped'")
        assert c.execute(q).scalar() == 2
