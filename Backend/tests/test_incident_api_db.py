"""B4.5 end-to-end (app replay): alur Create Incident Report, restart, soft ref laporan lama."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.main import create_app
from tests.conftest import ORIGIN
from tests.test_alert_persistence_api import login

SHAPE = {
    "id", "title", "attackClass", "severity", "status", "srcIp", "dstIp", "startedAt", "endedAt",
    "alertIds", "alertCount", "mitre", "summary", "source", "report", "reportData", "reportMeta",
}  # fmt: skip
OLD_REPORT = (
    "INSERT INTO reports (report_id,incident_id,alert_id,version,created_at,created_by_name,"
    "ai_generated,severity,predicted_class,language,sha256,size_bytes,file_name) VALUES "
    "(:r,:i,NULL,1,'2026-12-01','x',0,'high','DoS','en','a',1,:f)"
)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("ALERT_RETENTION_DAYS", "0")
    monkeypatch.setenv("ALERT_MAX_ROWS", "0")
    monkeypatch.setenv("REPLAY_RESET_ON_START", "true")
    get_settings.cache_clear()
    with get_engine().begin() as c:
        for t in ("incident_alerts", "incidents", "reports", "alerts", "flows"):
            c.execute(text(f"DELETE FROM {t}"))
        c.execute(
            text("DELETE FROM counters WHERE name LIKE '%seq' OR name LIKE 'replay_%'")
        )
    try:
        yield
    finally:
        get_settings.cache_clear()


def first_alert(c: TestClient) -> str:
    return str(c.get("/api/alerts?pageSize=1&sortDir=asc").json()["items"][0]["id"])


def post(c: TestClient, aid: str, **extra: Any) -> Any:
    return c.post("/api/incidents", json={"alertId": aid, **extra}, headers=ORIGIN)


def old_report(report_id: str, incident: str) -> None:
    with get_engine().begin() as conn:
        conn.execute(
            text(OLD_REPORT),
            {"r": report_id, "i": incident, "f": f"{incident}_v1_20261201000000.pdf"},
        )


def test_create_incident_json_shape_status_codes_and_idempotency(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        aid = first_alert(c)
        r = post(c, aid)
        assert r.status_code == 201 and set(r.json()) >= SHAPE
        inc = r.json()
        assert (
            inc["id"] == "INC-0001"
            and inc["alertIds"] == [aid]
            and inc["status"] == "open"
        )
        again = post(c, aid)
        assert (
            again.status_code == 200 and again.json()["id"] == "INC-0001"
        )  # idempoten per alert
        assert post(c, "alert-9999").status_code == 404
        listed = c.get("/api/incidents").json()
        assert [i["id"] for i in listed] == ["INC-0001"] and set(listed[0]) >= SHAPE
        detail = c.get("/api/incidents/INC-0001").json()
        assert (
            set(detail) == {"incident", "alerts"} and detail["alerts"][0]["id"] == aid
        )
        assert (
            detail["alerts"][0]["incidentId"] == "INC-0001"
        )  # alerts.incident_id terisi
        assert c.get("/api/incidents/INC-9999").status_code == 404


def test_status_patch_persists_and_survives_restart(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        post(c, first_alert(c))
        r = c.patch(
            "/api/incidents/INC-0001", json={"status": "mitigated"}, headers=ORIGIN
        )
        assert r.status_code == 200 and r.json()["status"] == "mitigated"
        miss = c.patch(
            "/api/incidents/INC-9999", json={"status": "closed"}, headers=ORIGIN
        )
        assert miss.status_code == 404
        bad = c.patch(
            "/api/incidents/INC-0001", json={"status": "bogus"}, headers=ORIGIN
        )
        assert bad.status_code == 422
    with get_engine().connect() as conn:
        row = conn.execute(
            text("SELECT status, updated_by_user_id FROM incidents")
        ).one()
    assert row[0] == "mitigated" and row[1] is not None
    with TestClient(create_app()) as c2:  # restart
        login(c2)
        got = c2.get("/api/incidents/INC-0001").json()["incident"]
        assert got["status"] == "mitigated" and got["alertIds"]
        assert [i["id"] for i in c2.get("/api/incidents?status=mitigated").json()] == [
            "INC-0001"
        ]
        assert c2.get("/api/incidents?status=open").json() == []


def test_new_incident_after_restart_continues_the_numbering(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        alerts = c.get("/api/alerts?pageSize=2&sortDir=asc").json()["items"]
        assert post(c, alerts[0]["id"]).json()["id"] == "INC-0001"
    with TestClient(create_app()) as c2:
        login(c2)
        assert (
            post(c2, alerts[1]["id"]).json()["id"] == "INC-0002"
        )  # bukan INC-0001 lagi


def test_old_report_numbers_are_skipped_after_restart(env: None) -> None:
    old_report("rpt-0000000000a3", "INC-0003")
    with TestClient(create_app()) as c:
        login(c)
        assert (
            post(c, first_alert(c)).json()["id"] == "INC-0004"
        )  # laporan lama merujuk INC-0003


def test_report_of_a_missing_incident_still_lists_in_reports(env: None) -> None:
    old_report("rpt-0000000000b1", "INC-0002")
    with TestClient(create_app()) as c:
        login(c)
        body = c.get("/api/reports").json()
        assert any(i["reportId"] == "rpt-0000000000b1" for i in body["items"])
        meta = c.get("/api/reports/rpt-0000000000b1")
        assert (
            meta.status_code == 200 and meta.json()["incidentId"] == "INC-0002"
        )  # soft ref
        assert (
            c.get("/api/incidents/INC-0002").status_code == 404
        )  # insidennya memang tidak ada
