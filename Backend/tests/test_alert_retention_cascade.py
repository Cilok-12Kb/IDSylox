"""B4.4a: pemangkasan ikut menghapus chat_messages terkait, berjalan per batch, dipicu penulis setelah flush."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.services.alert_writer import AlertWriter
from app.services.retention import prune_alerts
from tests.b44_helpers import T0, count, make_record, sf_of
from tests.db_helpers import migrated_engine

NOW = T0 + timedelta(days=10)
CHAT = (
    "INSERT INTO chat_messages (user_id,ref_id,author,content,lang,cached,fallback,"
    "truncated,out_of_scope_ip,superseded,created_at) "
    "VALUES ('u',:r,'user','x','en',0,0,0,0,0,'2026-01-01')"
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "c.db")
    yield e
    e.dispose()


def seed(
    engine: Engine, specs: list[tuple[int, timedelta]], **kw: object
) -> AlertWriter:
    w = AlertWriter(
        session_factory=sf_of(engine),
        batch_size=1000,
        interval=0.01,
        **kw,  # type: ignore[arg-type]
    )

    async def go() -> None:
        w.start()
        for n, age in specs:
            await w.put(make_record(n, ts=NOW - age))
        await w.stop()

    asyncio.run(go())
    return w


def test_chat_messages_of_pruned_alerts_are_removed_others_kept(engine: Engine) -> None:
    seed(engine, [(1, timedelta(days=9)), (2, timedelta(days=1))])
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO users (id,email,name,password_hash,created_at) "
                "VALUES ('u','a@x.co','A','h','2026-01-01')"
            )
        )
        for ref in ("alert-0001", "alert-0002", None):
            c.execute(text(CHAT), {"r": ref})
    prune_alerts(sf_of(engine), retention_days=7, max_rows=0, now=NOW)
    with engine.connect() as c:
        left = (
            c.execute(text("SELECT ref_id FROM chat_messages ORDER BY id"))
            .scalars()
            .all()
        )
    assert left == [
        "alert-0002",
        None,
    ]  # milik alert terpangkas hilang; thread tanpa alert tetap


def test_prune_runs_in_batches_and_reports_each_id(engine: Engine) -> None:
    seed(engine, [(n, timedelta(days=9)) for n in range(1, 1201)])
    gone = prune_alerts(sf_of(engine), retention_days=7, max_rows=0, now=NOW)
    assert len(gone) == 1200 and len(set(gone)) == 1200
    assert count(engine, "alerts") == 0 and count(engine, "flows") == 0


def test_writer_prunes_after_flush_and_notifies_the_memory_cache(
    engine: Engine,
) -> None:
    pruned: list[str] = []
    seed(
        engine,
        [(n, timedelta(hours=10 - n)) for n in range(1, 7)],
        max_rows=3,
        on_pruned=pruned.extend,
    )
    assert count(engine, "alerts") == 3
    assert sorted(pruned) == ["alert-0001", "alert-0002", "alert-0003"]
