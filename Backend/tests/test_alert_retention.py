"""B4.4a: retensi alert: umur & jumlah, terlindungi (laporan/insiden) tidak terhapus."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.services.alert_writer import AlertWriter
from app.services.retention import (
    incident_alert_ids,
    protected_alert_ids,
    prune_alerts,
)
from tests.b44_helpers import T0, count, ids, make_record, sf_of
from tests.db_helpers import migrated_engine

NOW = T0 + timedelta(days=10)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "r.db")
    yield e
    e.dispose()


def seed(engine: Engine, specs: list[tuple[int, int]]) -> None:
    """specs: (nomor alert, umur dalam hari relatif terhadap NOW)."""

    async def go() -> None:
        w = AlertWriter(session_factory=sf_of(engine), batch_size=1000, interval=0.01)
        w.start()
        for n, age in specs:
            await w.put(make_record(n, ts=NOW - timedelta(days=age)))
        await w.stop()

    asyncio.run(go())


def prune(engine: Engine, **kw: object) -> list[str]:
    return prune_alerts(sf_of(engine), now=NOW, **kw)  # type: ignore[arg-type]


def add_report(engine: Engine, alert_id: str) -> None:
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO reports (report_id,incident_id,alert_id,version,created_at,created_by_name,"
                "ai_generated,severity,predicted_class,language,sha256,size_bytes,file_name) VALUES "
                "('rpt-000000000001','INC-1',:a,1,'2026-12-01','x',0,'high','DoS','en',"
                "'a',1,'INC-1_v1_20261201000000.pdf')"
            ),
            {"a": alert_id},
        )


def test_prune_by_age(engine: Engine) -> None:
    seed(engine, [(1, 9), (2, 8), (3, 6), (4, 1)])
    gone = prune(engine, retention_days=7, max_rows=0)
    assert sorted(gone) == ["alert-0001", "alert-0002"]
    assert ids(engine) == ["alert-0003", "alert-0004"]
    assert count(engine, "flows") == 2  # flow pemicu ikut terhapus


def test_prune_by_count_removes_the_oldest(engine: Engine) -> None:
    seed(engine, [(n, 20 - n) for n in range(1, 11)])  # alert-0001 paling tua
    gone = prune(engine, retention_days=0, max_rows=6)
    assert sorted(gone) == [f"alert-{n:04d}" for n in range(1, 5)]
    assert count(engine, "alerts") == 6 and count(engine, "flows") == 6


def test_age_and_count_combine_without_double_counting(engine: Engine) -> None:
    seed(engine, [(1, 9), (2, 5), (3, 4), (4, 3), (5, 2), (6, 1)])
    prune(
        engine, retention_days=7, max_rows=3
    )  # umur membuang 1; jumlah membuang 2 lagi
    assert ids(engine) == ["alert-0004", "alert-0005", "alert-0006"]


def test_no_limits_means_nothing_is_pruned(engine: Engine) -> None:
    seed(engine, [(1, 100), (2, 50)])
    assert prune(engine, retention_days=0, max_rows=0) == []
    assert count(engine, "alerts") == 2


def test_alerts_referenced_by_reports_are_protected(engine: Engine) -> None:
    seed(engine, [(1, 9), (2, 9), (3, 9)])
    add_report(engine, "alert-0002")
    gone = prune(engine, retention_days=7, max_rows=0)
    assert sorted(gone) == ["alert-0001", "alert-0003"]
    assert ids(engine) == ["alert-0002"] and count(engine, "flows") == 1


def test_alerts_referenced_by_incidents_are_protected_by_both_limits(
    engine: Engine,
) -> None:
    seed(engine, [(n, 9 - n) for n in range(1, 6)])
    incidents = [{"id": "INC-1", "alertIds": ["alert-0001", "alert-0002"]}]
    gone = prune(engine, retention_days=0, max_rows=2, incidents=incidents)
    assert sorted(gone) == ["alert-0003", "alert-0004", "alert-0005"]
    assert ids(engine) == ["alert-0001", "alert-0002"]
    seed(engine, [(6, 9), (7, 9)])  # tua, tidak terlindungi
    gone2 = prune(engine, retention_days=7, max_rows=0, incidents=incidents)
    assert sorted(gone2) == ["alert-0006", "alert-0007"]
    assert "alert-0001" in ids(engine)  # terlindungi walau lewat umur


def test_protected_ids_come_from_one_function(engine: Engine) -> None:
    seed(engine, [(1, 9)])
    add_report(engine, "alert-0001")
    with sf_of(engine)() as s:
        assert protected_alert_ids(s, []) == {"alert-0001"}  # dari tabel reports
        both = protected_alert_ids(s, [{"alertIds": ["alert-0009"]}, {"alertIds": []}])
    assert both == {"alert-0001", "alert-0009"}  # + insiden
    assert incident_alert_ids(s, None) == set()
