"""B4.4b: resume replay: posisi tersimpan, reset, CSV/seed berganti, posisi maju hanya setelah flush."""

from __future__ import annotations

import asyncio
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.services.alert_repo import AlertRepo, traffic_only
from app.services.alert_writer import AlertWriter
from app.services.replay_resume import CURSOR, FINGERPRINT, fingerprint, plan_resume
from app.services.traffic import TrafficEvent
from tests.b44_helpers import Tick, make_record, sf_of
from tests.db_helpers import migrated_engine

SRC = Path(__file__).resolve().parents[1] / "models" / "golden_test_raw.csv"
EV = TrafficEvent("2026-12-09T12:00:00Z", "Benign", False, 1, False)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "r.db")
    yield e
    e.dispose()


@pytest.fixture
def csv(tmp_path: Path) -> Path:
    p = tmp_path / "replay.csv"
    shutil.copyfile(SRC, p)
    return p


def saved(engine: Engine, name: str) -> int | None:
    with engine.connect() as c:
        return c.execute(
            text("SELECT value FROM counters WHERE name=:n"), {"n": name}
        ).scalar()


def cursor_of(engine: Engine, value: int) -> None:
    with engine.begin() as c:
        c.execute(
            text("UPDATE counters SET value=:v WHERE name=:n"),
            {"v": value, "n": CURSOR},
        )


def test_first_start_is_fresh_then_resumes_from_the_saved_position(
    engine: Engine, csv: Path
) -> None:
    repo = AlertRepo(sf_of(engine))
    p1 = plan_resume(repo, csv, 42, reset=False)
    assert (p1.start, p1.reason) == (0, "fresh")
    cursor_of(engine, 37)
    p2 = plan_resume(repo, csv, 42, reset=False)
    assert (p2.start, p2.reason) == (37, "resumed")  # tanpa prefill ulang


def test_reset_on_start_begins_at_zero_but_keeps_id_counters(
    engine: Engine, csv: Path
) -> None:
    repo = AlertRepo(sf_of(engine))
    plan_resume(repo, csv, 42, reset=False)
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO counters (name,value) VALUES ('alert_seq',900),('flow_seq',100900)"
            )
        )
    cursor_of(engine, 55)
    p = plan_resume(repo, csv, 42, reset=True)
    assert (p.start, p.reason) == (0, "reset") and saved(engine, CURSOR) == 0
    assert (
        saved(engine, "alert_seq") == 900 and saved(engine, "flow_seq") == 100900
    )  # ID tidak reset
    assert repo.seqs() == (900, 100900)


def test_changed_csv_content_size_name_or_seed_restarts_with_info_log(
    engine: Engine, csv: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    repo = AlertRepo(sf_of(engine))
    plan_resume(repo, csv, 42, reset=False)
    cursor_of(engine, 20)
    caplog.set_level("INFO", logger="idsylox.replay.resume")
    assert plan_resume(repo, csv, 42, reset=False).reason == "resumed"
    with csv.open("a", encoding="utf-8") as fh:  # ukuran + isi berubah
        fh.write("\n")
    p = plan_resume(repo, csv, 42, reset=False)
    assert (p.start, p.reason) == (0, "changed")
    assert any("berubah" in m for m in caplog.messages)
    # setelah "changed" fingerprint baru tersimpan: start berikutnya dengan berkas sama melanjutkan lagi
    cursor_of(engine, 20)
    assert plan_resume(repo, csv, 42, reset=False).reason == "resumed"
    cursor_of(engine, 20)
    assert (
        plan_resume(repo, csv, 7, reset=False).reason == "changed"
    )  # seed berbeda = urutan beda
    cursor_of(engine, 20)
    renamed = tmp_path / "other-name.csv"
    shutil.copyfile(csv, renamed)
    assert (
        plan_resume(repo, renamed, 7, reset=False).reason == "changed"
    )  # nama berkas berganti


def test_fingerprint_depends_on_name_size_content_and_seed(
    csv: Path, tmp_path: Path
) -> None:
    a = fingerprint(csv, 42)
    assert a == fingerprint(csv, 42) and a != fingerprint(csv, 43)
    twin = tmp_path / "twin.csv"
    shutil.copyfile(csv, twin)
    assert fingerprint(twin, 42) != a  # nama berkas berbeda
    assert 0 <= a < 2**63  # muat di INTEGER signed 64-bit


def test_cursor_only_advances_after_the_batch_is_flushed(engine: Engine) -> None:
    async def go() -> None:
        w = AlertWriter(
            session_factory=sf_of(engine),
            batch_size=1000,
            interval=3600.0,
            clock=Tick(),
        )
        w.start()
        await w.put(traffic_only(EV, 1))
        await w.put(make_record(1))
        await w.put(traffic_only(EV, 2))
        await asyncio.sleep(0.2)
        assert (
            saved(engine, CURSOR) is None
        )  # sudah dibaca/diproses, BELUM ter-flush: posisi belum maju
        assert w.flushed_cursor is None
        await w.flush_now()
        assert saved(engine, CURSOR) == 2 and w.flushed_cursor == 2
        await w.put(traffic_only(EV, 5))
        assert saved(engine, CURSOR) == 2  # tertunda lagi: tetap 2
        await w.stop()
        assert saved(engine, CURSOR) == 5

    asyncio.run(go())


def test_failed_flush_does_not_advance_the_cursor(engine: Engine) -> None:
    async def go() -> None:
        w = AlertWriter(
            session_factory=sf_of(engine), batch_size=2, interval=3600.0, clock=Tick()
        )
        w.start()
        await w.put(make_record(1))
        await w.put(make_record(1))  # PK ganda -> batch gagal
        await asyncio.sleep(0.3)
        await w.stop()
        assert w.dropped == 2

    asyncio.run(go())
    assert (
        saved(engine, CURSOR) is None
    )  # posisi tidak maju pada batch yang gagal -> baris diproses ulang


def test_fingerprint_counter_name_is_stable() -> None:
    assert (CURSOR, FINGERPRINT) == ("replay_cursor", "replay_fingerprint")
