"""B4.4b: traffic_buckets: upsert aditif, SEMUA flow (termasuk Benign), pangkas > 24 jam, bertahan restart."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.services import traffic
from app.services.alert_repo import traffic_only
from app.services.alert_writer import AlertWriter
from app.services.traffic import TrafficEvent, minute_key
from tests.b44_helpers import T0, count, make_record, sf_of
from tests.db_helpers import migrated_engine

NOW = T0 + timedelta(hours=1)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "t.db")
    yield e
    e.dispose()


def ev(
    minute: datetime, cls: str = "Benign", nbytes: int = 100, alert: bool = False
) -> TrafficEvent:
    return TrafficEvent(minute_key(minute), cls, cls != "Benign", nbytes, alert)


def apply(engine: Engine, events: list[TrafficEvent]) -> None:
    with sf_of(engine)() as s:
        traffic.upsert(s, events)
        s.commit()


def row(engine: Engine, minute: datetime) -> tuple[int, ...] | None:
    with engine.connect() as c:
        r = c.execute(
            text(
                "SELECT benign,malicious,bytes_total,alerts FROM traffic_buckets WHERE minute=:m"
            ),
            {"m": minute_key(minute)},
        ).first()
    return tuple(r) if r else None


def test_upsert_is_additive_across_batches_in_the_same_minute(engine: Engine) -> None:
    apply(engine, [ev(T0), ev(T0), ev(T0, "DoS", 50, True)])
    assert row(engine, T0) == (2, 1, 250, 1)
    apply(
        engine, [ev(T0, "Worms", 10, True), ev(T0 + timedelta(minutes=1))]
    )  # batch lain, menit sama
    assert row(engine, T0) == (2, 2, 260, 2)
    assert row(engine, T0 + timedelta(minutes=1)) == (1, 0, 100, 0)


def test_per_class_counts_include_benign(engine: Engine) -> None:
    apply(engine, [ev(T0), ev(T0), ev(T0, "DoS"), ev(T0 + timedelta(minutes=2), "DoS")])
    with sf_of(engine)() as s:
        assert traffic.read_class_counts(s, NOW) == {"Benign": 2, "DoS": 2}


def test_read_traffic_has_1440_points_and_old_chart_shape(engine: Engine) -> None:
    apply(engine, [ev(NOW, "Benign", 600), ev(NOW, "DoS", 1200, True)])
    with sf_of(engine)() as s:
        series = traffic.read_traffic(s, NOW)
    assert len(series) == 1440
    assert set(series[0]) == {
        "timestamp",
        "benign",
        "malicious",
        "flowsPerSec",
        "bytesPerSec",
        "alerts",
    }
    last = series[-1]
    assert last["timestamp"] == NOW.replace(second=0, microsecond=0).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    assert (last["benign"], last["malicious"], last["alerts"]) == (1, 1, 1)
    assert last["flowsPerSec"] == round(2 / 60, 2) and last["bytesPerSec"] == round(
        1800 / 60
    )
    assert all(
        p["benign"] == p["malicious"] == 0 for p in series[:-1]
    )  # menit kosong = 0
    stamps = [p["timestamp"] for p in series]
    assert stamps == sorted(stamps)


def test_prune_removes_buckets_older_than_24h_only(engine: Engine) -> None:
    old = NOW - timedelta(hours=25)
    edge = traffic.window_start(NOW)  # menit tertua yang masih di dalam jendela
    apply(engine, [ev(old), ev(old, "DoS"), ev(edge), ev(NOW)])
    with sf_of(engine)() as s:
        removed = traffic.prune(s, NOW)
        s.commit()
    assert removed == 1
    assert (
        row(engine, old) is None
        and row(engine, edge) is not None
        and row(engine, NOW) is not None
    )
    assert (
        count(engine, "traffic_class_buckets") == 2
    )  # bucket kelas lama ikut terhapus


def test_writer_writes_traffic_in_the_same_batch_including_benign_only_records(
    engine: Engine,
) -> None:
    async def go() -> None:
        w = AlertWriter(session_factory=sf_of(engine), batch_size=1000, interval=0.01)
        w.start()
        await w.put(
            make_record(1, ts=datetime.now(UTC))
        )  # alert tanpa event (traffic=None) -> tidak dihitung
        await w.put(
            traffic_only(ev(datetime.now(UTC)), 5)
        )  # Benign: hanya agregat + posisi
        await w.put(traffic_only(ev(datetime.now(UTC), "DoS", 7, True), 6))
        await w.stop()
        assert w.flushed_cursor == 6

    asyncio.run(go())
    assert (
        count(engine, "alerts") == 1 and count(engine, "flows") == 1
    )  # Benign tidak membuat flow/alert
    with engine.connect() as c:
        tot = c.execute(
            text(
                "SELECT SUM(benign), SUM(malicious), SUM(bytes_total) FROM traffic_buckets"
            )
        ).one()
        cur = c.execute(
            text("SELECT value FROM counters WHERE name='replay_cursor'")
        ).scalar()
    assert tuple(tot) == (1, 1, 107) and cur == 6


def test_buckets_survive_engine_close_and_reopen(tmp_path: Path) -> None:
    db = tmp_path / "r.db"
    e1 = migrated_engine(db)
    apply(e1, [ev(T0), ev(T0, "DoS", 10, True)])
    e1.dispose()
    e2 = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        assert row(e2, T0) == (1, 1, 110, 1)
        apply(e2, [ev(T0)])  # upsert melanjutkan, bukan menimpa
        assert row(e2, T0) == (2, 1, 210, 1)
    finally:
        e2.dispose()
