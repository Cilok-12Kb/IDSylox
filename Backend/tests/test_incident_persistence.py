"""B4.5: insiden bertahan restart; status & alert terkait; alerts.incident_id konsisten; user dihapus -> SET NULL."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.services.incident_repo import IncidentRepo
from tests.b44_helpers import count, sf_of
from tests.b45_helpers import add_users, api_alert, create, seed_alerts
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "p.db")
    add_users(e)
    yield e
    e.dispose()


def test_incident_survives_engine_close_and_reopen_with_links_and_status(
    tmp_path: Path,
) -> None:
    db = tmp_path / "r.db"
    e1 = migrated_engine(db)
    add_users(e1)
    seed_alerts(e1, 2)
    repo1 = IncidentRepo(sf_of(e1))
    inc, _ = create(repo1, e1, "alert-0001")
    repo1.set_status(inc["id"], "investigating", "u2")
    repo1.add_alerts(inc["id"], ["alert-0002"], "u2")
    e1.dispose()  # engine ditutup
    e2 = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        got = IncidentRepo(sf_of(e2)).get("INC-0001")
        assert got is not None and got["status"] == "investigating"
        assert (
            got["alertIds"] == ["alert-0001", "alert-0002"] and got["alertCount"] == 2
        )
        assert got["source"] == "ai_report" and got["report"] == "# laporan"
        assert got["mitre"] == [{"id": "T1190", "name": "x"}]
        assert got["reportMeta"] == {"fallback": True} and got["reportData"] is None
        assert api_alert(e2, "alert-0002")["incidentId"] == "INC-0001"
        with e2.connect() as c:
            q = text("SELECT created_by_user_id, updated_by_user_id FROM incidents")
            assert tuple(c.execute(q).one()) == (
                "u1",
                "u2",
            )  # pembuat dan pengubah terakhir
    finally:
        e2.dispose()


def test_alerts_incident_id_is_consistent_with_incident_alerts(engine: Engine) -> None:
    seed_alerts(engine, 3)
    repo = IncidentRepo(sf_of(engine))
    inc, _ = create(repo, engine, "alert-0001")
    repo.add_alerts(
        inc["id"], ["alert-0002", "alert-0003", "alert-0002"], "u1"
    )  # dobel diabaikan
    with engine.connect() as c:
        pairs = c.execute(text("SELECT id, incident_id FROM alerts ORDER BY id")).all()
        q = text(
            "SELECT alert_id FROM incident_alerts WHERE incident_id='INC-0001' ORDER BY position"
        )
        links = c.execute(q).scalars().all()
    assert [p[1] for p in pairs] == ["INC-0001"] * 3
    assert links == ["alert-0001", "alert-0002", "alert-0003"]
    again, created = create(repo, engine, "alert-0001")  # idempoten per alert
    assert (
        again["id"] == "INC-0001"
        and created is False
        and count(engine, "incidents") == 1
    )


def test_an_alert_already_in_an_incident_keeps_its_incident_id(engine: Engine) -> None:
    seed_alerts(engine, 2)
    repo = IncidentRepo(sf_of(engine))
    first, _ = create(repo, engine, "alert-0001")
    second, _ = create(repo, engine, "alert-0002")
    repo.add_alerts(second["id"], ["alert-0001"], "u1")
    assert api_alert(engine, "alert-0001")["incidentId"] == first["id"]  # tidak ditimpa
    got = repo.get(second["id"])
    assert got is not None and "alert-0001" in got["alertIds"]


def test_status_filters_and_unknown_incident(engine: Engine) -> None:
    seed_alerts(engine, 3)
    repo = IncidentRepo(sf_of(engine))
    for k in (1, 2, 3):
        create(repo, engine, f"alert-000{k}")
    repo.set_status("INC-0002", "closed", "u1")
    assert [i["id"] for i in repo.list(status="closed")] == ["INC-0002"]
    assert len(repo.list()) == 3 and repo.list(severity="nope") == []
    assert (
        repo.set_status("INC-9999", "closed", "u1") is None
        and repo.get("INC-9999") is None
    )


def test_deleting_a_user_nulls_incident_authors_but_keeps_the_incident(
    engine: Engine,
) -> None:
    seed_alerts(engine, 1)
    repo = IncidentRepo(sf_of(engine))
    create(repo, engine, "alert-0001", "u1")
    repo.set_status("INC-0001", "closed", "u1")
    with engine.begin() as c:
        c.execute(text("DELETE FROM users WHERE id='u1'"))
    with engine.connect() as c:
        q = text("SELECT created_by_user_id, updated_by_user_id, status FROM incidents")
        assert tuple(c.execute(q).one()) == (None, None, "closed")
    assert repo.get("INC-0001") is not None
