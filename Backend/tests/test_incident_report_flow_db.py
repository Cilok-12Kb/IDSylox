"""B4.5: alur Create Incident Report -> PDF pada insiden di DB ("Saved as INC" / reportMeta tetap berfungsi)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.main import create_app
from tests.conftest import ORIGIN
from tests.test_alert_persistence_api import login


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


def test_create_incident_then_pdf_report_updates_the_incident_in_the_db(
    env: None,
) -> None:
    with TestClient(create_app()) as c:
        login(c)
        aid = c.get("/api/alerts?pageSize=1&sortDir=asc").json()["items"][0]["id"]
        inc = c.post("/api/incidents", json={"alertId": aid}, headers=ORIGIN).json()
        r = c.post(
            f"/api/incidents/{inc['id']}/reports",
            json={"language": "id"},
            headers=ORIGIN,
        )
        assert r.status_code == 201, r.text
        item = r.json()
        assert (
            item["incidentId"] == inc["id"]
            and item["version"] == 1
            and item["alertId"] == aid
        )
        got = c.get(f"/api/incidents/{inc['id']}").json()[
            "incident"
        ]  # "Saved as INC" / reportMeta
        assert got["latestReportId"] == item["reportId"]
        assert (
            got["reportMeta"]["fallback"] is True
            and got["reportMeta"]["reason"] == "disabled"
        )
        assert got["report"]  # markdown laporan tersimpan
        v2 = c.post(
            f"/api/incidents/{inc['id']}/reports",
            json={"language": "en"},
            headers=ORIGIN,
        )
        assert v2.json()["version"] == 2
        assert c.get("/api/reports?incidentId=" + inc["id"]).json()["total"] == 2
        miss = c.post(
            "/api/incidents/INC-9999/reports", json={"language": "en"}, headers=ORIGIN
        )
        assert miss.status_code == 404
    with TestClient(create_app()) as c2:  # restart: laporan + insiden bertahan
        login(c2)
        got2 = c2.get("/api/incidents/INC-0001").json()["incident"]
        assert (
            got2["latestReportId"] == v2.json()["reportId"]
            and got2["reportMeta"]["fallback"] is True
        )
        assert c2.get("/api/reports?incidentId=INC-0001").json()["total"] == 2


def test_notifications_and_search_read_incidents_from_the_db(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        alerts = c.get("/api/alerts?pageSize=2&sortDir=asc").json()["items"]
        for a in alerts:
            c.post("/api/incidents", json={"alertId": a["id"]}, headers=ORIGIN)
        notes = c.get("/api/notifications").json()
        assert [n["id"] for n in notes] == ["ntf-1", "ntf-2"] and all(
            "INC-" in n["title"] for n in notes
        )
        found = c.get("/api/search?q=INC-0001").json()
        assert [i["id"] for i in found["incidents"]] == ["INC-0001"]
    with TestClient(create_app()) as c2:  # restart: notifikasi tetap ada (bukan memori)
        login(c2)
        assert len(c2.get("/api/notifications").json()) == 2
