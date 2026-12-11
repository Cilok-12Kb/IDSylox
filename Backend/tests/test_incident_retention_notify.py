"""B4.5: alert terkait insiden tidak terpangkas retensi (sumber = tabel incident_alerts); notifikasi dari DB."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine

from app.services.incident_repo import IncidentRepo
from app.services.retention import protected_alert_ids, prune_alerts
from tests.b44_helpers import T0, count, ids, sf_of
from tests.b45_helpers import add_users, create, seed_alerts
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "n.db")
    add_users(e)
    yield e
    e.dispose()


def test_incident_alerts_are_protected_and_incidents_are_never_deleted(
    engine: Engine,
) -> None:
    seed_alerts(engine, 4)
    repo = IncidentRepo(sf_of(engine))
    create(repo, engine, "alert-0001")
    with sf_of(engine)() as s:
        assert protected_alert_ids(s) == {
            "alert-0001"
        }  # dari tabel incident_alerts, bukan memori
    gone = prune_alerts(
        sf_of(engine), retention_days=7, max_rows=0, now=T0 + timedelta(days=30)
    )
    assert sorted(gone) == ["alert-0002", "alert-0003", "alert-0004"]
    assert ids(engine) == ["alert-0001"] and count(engine, "incidents") == 1
    assert repo.get("INC-0001") is not None  # insiden tetap ada


def test_max_rows_also_spares_incident_alerts(engine: Engine) -> None:
    seed_alerts(engine, 5)
    create(IncidentRepo(sf_of(engine)), engine, "alert-0001")  # alert tertua dilindungi
    gone = prune_alerts(sf_of(engine), retention_days=0, max_rows=2)
    assert "alert-0001" not in gone and "alert-0001" in ids(engine)
    assert count(engine, "incidents") == 1


def test_report_referenced_alert_and_incident_alert_are_both_protected(
    engine: Engine,
) -> None:
    from tests.b45_helpers import old_report

    seed_alerts(engine, 3)
    create(IncidentRepo(sf_of(engine)), engine, "alert-0001")
    old_report(engine, "INC-0099", alert="alert-0002")
    with sf_of(engine)() as s:
        assert protected_alert_ids(s) == {"alert-0001", "alert-0002"}


def test_notifications_are_read_from_the_db(engine: Engine) -> None:
    seed_alerts(engine, 7)
    repo = IncidentRepo(sf_of(engine))
    assert repo.notifications() == []
    for k in range(1, 8):
        create(repo, engine, f"alert-{k:04d}")
    got = repo.notifications()
    assert len(got) == 5  # maksimal 5, seperti sebelumnya
    assert set(got[0]) == {"id", "title", "severity", "timestamp", "read"}
    assert got[0]["id"] == "ntf-1" and got[0]["title"].startswith("INC-")
    assert [n["read"] for n in got] == [False, False, True, True, True]
    assert len(repo.recent(2)) == 2


def test_search_incidents_is_case_insensitive_and_literal(engine: Engine) -> None:
    seed_alerts(engine, 2)
    repo = IncidentRepo(sf_of(engine))
    create(repo, engine, "alert-0001")
    create(repo, engine, "alert-0002")
    assert [i["id"] for i in repo.search("inc-0002")] == ["INC-0002"]
    assert (
        len(repo.search("[ai report]")) == 2
        and repo.search("%") == []
        and repo.search("a_b") == []
    )
