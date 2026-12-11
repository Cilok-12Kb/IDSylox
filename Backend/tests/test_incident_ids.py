"""B4.5: ID insiden dari counters, melewati nomor yang dirujuk laporan/chat lama, tanpa ID kembar."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.services.incident_repo import (
    IncidentRepo,
    highest_referenced_incident,
    seed_incident_seq,
)
from tests.b44_helpers import count, sf_of
from tests.b45_helpers import add_users, create, old_report, seed_alerts
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "i.db")
    add_users(e)
    yield e
    e.dispose()


def test_first_incident_is_inc_0001_and_ids_come_from_counters(engine: Engine) -> None:
    seed_alerts(engine, 3)
    repo = IncidentRepo(sf_of(engine))
    ids = [create(repo, engine, f"alert-000{k}")[0]["id"] for k in (1, 2, 3)]
    assert ids == ["INC-0001", "INC-0002", "INC-0003"]
    with engine.connect() as c:
        q = text("SELECT value FROM counters WHERE name='incident_seq'")
        assert c.execute(q).scalar() == 3


def test_new_incident_skips_numbers_referenced_by_old_reports(engine: Engine) -> None:
    old_report(engine, "INC-0003")
    with sf_of(engine)() as s:
        assert highest_referenced_incident(s) == 3
    assert seed_incident_seq(sf_of(engine)) == 3
    seed_alerts(engine, 1)
    inc, created = create(IncidentRepo(sf_of(engine)), engine, "alert-0001")
    assert created and inc["id"] == "INC-0004"  # bukan INC-0001


def test_seed_considers_chat_and_existing_incidents_and_never_goes_down(
    engine: Engine,
) -> None:
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO chat_messages (user_id,ref_id,author,content,lang,cached,fallback,truncated,"
                "out_of_scope_ip,superseded,created_at) "
                "VALUES ('u1','INC-0007','user','x','en',0,0,0,0,0,'2026-01-01')"
            )
        )
    assert seed_incident_seq(sf_of(engine)) == 7  # dari chat_messages
    old_report(engine, "INC-0020")
    assert seed_incident_seq(sf_of(engine)) == 20
    assert seed_incident_seq(sf_of(engine)) == 20  # idempoten
    with engine.begin() as c:
        c.execute(text("UPDATE counters SET value=50 WHERE name='incident_seq'"))
    assert (
        seed_incident_seq(sf_of(engine)) == 50
    )  # penghitung lebih tinggi tidak diturunkan
    old_report(engine, "bukan-id", 2)  # ref tak berpola diabaikan
    assert seed_incident_seq(sf_of(engine)) == 50


def test_seed_with_nothing_referenced_keeps_counter_at_zero(engine: Engine) -> None:
    assert seed_incident_seq(sf_of(engine)) == 0
    seed_alerts(engine, 1)
    assert (
        create(IncidentRepo(sf_of(engine)), engine, "alert-0001")[0]["id"] == "INC-0001"
    )


def test_concurrent_creation_never_yields_duplicate_ids(engine: Engine) -> None:
    n = 12
    seed_alerts(engine, n)
    out: list[str] = []
    errors: list[BaseException] = []
    gate = threading.Barrier(n)

    def run(k: int) -> None:
        try:
            repo = IncidentRepo(sf_of(engine))
            gate.wait()
            out.append(create(repo, engine, f"alert-{k:04d}")[0]["id"])
        except BaseException as exc:  # noqa: BLE001 - dikumpulkan lalu di-assert
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(k,)) for k in range(1, n + 1)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not errors, errors
    assert sorted(out) == [f"INC-{k:04d}" for k in range(1, n + 1)]  # unik dan rapat
    assert count(engine, "incidents") == n


def test_concurrent_creation_for_the_same_alert_makes_exactly_one_incident(
    engine: Engine,
) -> None:
    seed_alerts(engine, 1)
    n = 8
    results: list[tuple[str, bool]] = []
    gate = threading.Barrier(n)

    def run() -> None:
        repo = IncidentRepo(sf_of(engine))
        gate.wait()
        inc, created = create(repo, engine, "alert-0001")
        results.append((inc["id"], created))

    threads = [threading.Thread(target=run) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert {i for i, _ in results} == {"INC-0001"} and sum(c for _, c in results) == 1
    assert count(engine, "incidents") == 1
