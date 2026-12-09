"""B4.1: ReportStore berbasis DB: versi, balapan, delete, bertahan setelah engine ditutup."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine

from app.db.models import Report
from app.db.session import make_engine
from app.reports.store import ReportStore
from tests.db_helpers import migrated_engine
from tests.reports_db_helpers import builder, count, sf_of

Env = tuple[Engine, Path, ReportStore]


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    engine = migrated_engine(tmp_path / "t.db")
    root = tmp_path / "reports"
    root.mkdir()
    yield engine, root, ReportStore(root, sf_of(engine))
    engine.dispose()


def test_create_does_not_write_index_json(env: Env) -> None:
    _, root, store = env
    item = store.create("INC-0001", builder())
    assert item["version"] == 1
    assert not (root / "index.json").exists()
    assert len(list(root.glob("*.pdf"))) == 1


def test_version_continues_after_restart_and_data_survives(tmp_path: Path) -> None:
    db, root = tmp_path / "r.db", tmp_path / "reports"
    e1 = migrated_engine(db)
    s1 = ReportStore(root, sf_of(e1))
    first = [s1.create("INC-0001", builder()) for _ in range(2)]
    other = s1.create("INC-0002", builder())
    assert [x["version"] for x in first] == [1, 2] and other["version"] == 1
    e1.dispose()  # engine ditutup

    e2 = make_engine(f"sqlite:///{db.as_posix()}")  # dibuka ulang
    try:
        s2 = ReportStore(root, sf_of(e2))
        ids = [i["reportId"] for i in s2.list(incident_id="INC-0001")]
        assert ids == [first[1]["reportId"], first[0]["reportId"]]
        assert s2.create("INC-0001", builder())["version"] == 3  # berlanjut
        got = s2.get(first[0]["reportId"])
        assert got is not None and s2.pdf_path(got) is not None
    finally:
        e2.dispose()


def test_concurrent_creates_get_unique_versions(env: Env) -> None:
    engine, root, _ = env
    stores = [ReportStore(root, sf_of(engine)) for _ in range(6)]  # lock per instance
    out: list[int] = []
    errors: list[BaseException] = []
    gate = threading.Barrier(len(stores))

    def run(st: ReportStore) -> None:
        try:
            gate.wait()
            out.append(int(st.create("INC-0001", builder())["version"]))
        except BaseException as exc:  # noqa: BLE001 - dikumpulkan lalu di-assert
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(st,)) for st in stores]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not errors, errors
    assert sorted(out) == list(range(1, len(stores) + 1))
    assert count(engine) == len(stores)
    assert len(list(root.glob("*.pdf"))) == len(stores)  # tiap versi punya file sendiri


def test_version_conflict_is_retried(
    env: Env, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    engine, _, store = env
    real = ReportStore._next_version
    calls = {"n": 0}

    def stale(self: ReportStore, incident_id: str) -> int:
        calls["n"] += 1
        return (
            1 if calls["n"] == 1 else real(self, incident_id)
        )  # pembacaan basi sekali

    store.create("INC-0001", builder())  # v1 sudah ada
    calls["n"] = 0
    monkeypatch.setattr(ReportStore, "_next_version", stale)
    caplog.set_level("WARNING", logger="idsylox.reports")
    item = store.create("INC-0001", builder())
    assert item["version"] == 2 and calls["n"] == 2
    assert any("bentrok" in m for m in caplog.messages)
    assert count(engine) == 2


def test_delete_removes_row_and_file_and_tolerates_missing_file(env: Env) -> None:
    _, root, store = env
    a, b = store.create("INC-0001", builder()), store.create("INC-0001", builder())
    item_a = store.get(a["reportId"])
    assert item_a is not None
    pdf_a = store.pdf_path(item_a)
    assert pdf_a is not None
    assert store.delete(a["reportId"]) is True
    assert not pdf_a.exists() and store.get(a["reportId"]) is None

    item_b = store.get(b["reportId"])
    assert item_b is not None
    pdf_b = store.pdf_path(item_b)
    assert pdf_b is not None
    pdf_b.unlink()  # file sudah hilang
    assert store.delete(b["reportId"]) is True  # tetap sukses
    assert store.get(b["reportId"]) is None
    assert store.delete(b["reportId"]) is False  # sudah tidak ada
    assert store.delete("rpt-../x") is False
    assert list(root.glob("*.pdf")) == []


def test_creator_user_id_is_stored_and_nulled_on_user_delete(env: Env) -> None:
    engine, _, store = env
    sf = sf_of(engine)
    with sf() as s:
        s.connection().exec_driver_sql(
            "INSERT INTO users (id,email,name,password_hash,created_at) "
            "VALUES ('u1','a@b.co','A','h','2026-01-01')"
        )
        s.commit()
    item = store.create("INC-0001", builder(), user_id="u1")
    with sf() as s:
        row = s.get(Report, item["reportId"])
        assert row is not None and row.created_by_user_id == "u1"
        s.connection().exec_driver_sql("DELETE FROM users WHERE id='u1'")
        s.commit()
    with sf() as s:
        row = s.get(Report, item["reportId"])
        assert row is not None and row.created_by_user_id is None
    assert store.get(item["reportId"]) is not None  # laporan tetap; nama snapshot tetap
