"""B4.4a: ID alert/flow berlanjut setelah restart, status alert bertahan, raw_json tanpa ground truth."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.services.alert_repo import AlertRepo
from app.services.alert_writer import AlertWriter
from tests.b44_helpers import Tick, make_record, sf_of
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "i.db")
    yield e
    e.dispose()


def writer(engine: Engine, **kw: object) -> AlertWriter:
    return AlertWriter(session_factory=sf_of(engine), **kw)  # type: ignore[arg-type]


def test_ids_continue_after_restart_and_never_collide(tmp_path: Path) -> None:
    db = tmp_path / "r.db"
    e1 = migrated_engine(db)

    async def first() -> None:
        w = writer(e1, batch_size=10, interval=0.05)
        w.start()
        for n in range(1, 11):
            await w.put(make_record(n))
        await w.stop()

    asyncio.run(first())
    e1.dispose()  # engine ditutup = restart
    e2 = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        repo = AlertRepo(sf_of(e2))
        assert repo.seqs() == (10, 100010)  # ID berikutnya = alert-0011 / flow-100011
        with e2.begin() as c:  # penghitung boleh melebihi tabel (alert sudah dipangkas)
            c.execute(text("UPDATE counters SET value=500 WHERE name='alert_seq'"))
        assert repo.seqs()[0] == 500
    finally:
        e2.dispose()


def test_status_change_persists_with_user_and_time(engine: Engine) -> None:
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO users (id,email,name,password_hash,created_at) "
                "VALUES ('u1','a@x.co','A','h','2026-01-01')"
            )
        )

    async def go() -> None:
        w = writer(engine, batch_size=1000, interval=3600.0, clock=Tick())
        w.start()
        await w.put(make_record(1))
        assert await w.set_status("alert-0001", "resolved", "u1") is True  # flush dulu
        assert await w.set_status("alert-9999", "resolved", "u1") is False
        await w.stop()

    asyncio.run(go())
    got = AlertRepo(sf_of(engine)).get_alert("alert-0001")
    assert got is not None and got["status"] == "resolved"
    with engine.connect() as c:
        row = c.execute(text("SELECT status_updated_by, updated_at FROM alerts")).one()
    assert row[0] == "u1" and row[1] is not None


def test_raw_json_never_contains_the_ground_truth_label(engine: Engine) -> None:
    async def go() -> None:
        w = writer(engine, batch_size=1)
        w.start()
        await w.put(make_record(1, truth="Worms"))
        await w.stop()

    asyncio.run(go())
    with engine.connect() as c:
        raw, gt = c.execute(text("SELECT raw_json, ground_truth FROM flows")).one()
    assert "SHOULD-NOT-BE-STORED" not in raw and "Attack_Label" not in raw
    assert gt == "Worms"  # hanya di kolom ground_truth
