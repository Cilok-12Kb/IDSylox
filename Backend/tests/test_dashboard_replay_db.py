"""B4.4b: dashboard & /alerts pada app replay sungguhan membaca DB; bentuk JSON tidak berubah."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.main import create_app
from tests.test_alert_persistence_api import login

GOLDEN = Path(__file__).resolve().parents[1] / "models" / "golden_test_raw.csv"
ORDER = ["low", "medium", "high", "critical"]


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    csv = tmp_path / "replay.csv"
    shutil.copyfile(GOLDEN, csv)
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", str(csv))
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("ALERT_RETENTION_DAYS", "0")
    monkeypatch.setenv("ALERT_MAX_ROWS", "0")
    monkeypatch.setenv("REPLAY_RESET_ON_START", "false")
    get_settings.cache_clear()
    with get_engine().begin() as c:
        for t in ("alerts", "flows", "traffic_buckets", "traffic_class_buckets"):
            c.execute(text(f"DELETE FROM {t}"))
        c.execute(
            text("DELETE FROM counters WHERE name LIKE '%seq' OR name LIKE 'replay_%'")
        )
    try:
        yield
    finally:
        get_settings.cache_clear()


def scalar(sql: str) -> Any:
    with get_engine().connect() as c:
        return c.execute(text(sql)).scalar()


def test_dashboard_traffic_from_db_and_json_shape_unchanged(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        d = c.get("/api/dashboard").json()
    assert set(d) == {
        "kpis", "traffic", "classDistribution", "recentAlerts", "topAttackers", "topPorts",
    }  # fmt: skip
    assert len(d["traffic"]) == 1440 and set(d["traffic"][0]) == {
        "timestamp", "benign", "malicious", "flowsPerSec", "bytesPerSec", "alerts",
    }  # fmt: skip
    assert (
        sum(p["benign"] + p["malicious"] for p in d["traffic"]) == 60
    )  # SEMUA flow, termasuk Benign
    assert sum(x["count"] for x in d["classDistribution"]) == 60
    alerts_total = int(scalar("SELECT COUNT(*) FROM alerts"))
    assert sum(p["alerts"] for p in d["traffic"]) == alerts_total
    assert len(d["recentAlerts"]) == min(10, alerts_total)


def test_dashboard_stats_survive_restart(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        first = c.get("/api/dashboard").json()
    with TestClient(create_app()) as c2:  # restart: lanjut, tanpa prefill ulang
        login(c2)
        second = c2.get("/api/dashboard").json()
    assert (
        sum(p["benign"] + p["malicious"] for p in second["traffic"]) == 60
    )  # bucket bertahan
    assert second["classDistribution"] == first["classDistribution"]
    assert (
        second["kpis"][2]["value"] == first["kpis"][2]["value"]
    )  # alert kritis aktif dari DB


def test_alerts_endpoint_lists_from_db_with_total(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        body = c.get("/api/alerts?pageSize=5&sortBy=severity&sortDir=desc").json()
        n = int(scalar("SELECT COUNT(*) FROM alerts"))
        assert body["total"] == n and len(body["items"]) == min(5, n)
        ranks = [ORDER.index(a["severity"]) for a in body["items"]]
        assert ranks == sorted(ranks, reverse=True)
        one = body["items"][0]
        assert c.get(f"/api/alerts?search={one['id']}").json()["total"] == 1
        assert c.get("/api/alerts?severity=nope").status_code == 422
        assert c.get("/api/alerts?page=0").status_code == 422


def test_status_filter_sees_a_change_made_through_the_api(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        aid = c.get("/api/alerts?pageSize=1").json()["items"][0]["id"]
        before = c.get("/api/alerts?status=resolved").json()["total"]
        r = c.patch(
            f"/api/alerts/{aid}",
            json={"status": "resolved"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert r.status_code == 200
        assert c.get("/api/alerts?status=resolved").json()["total"] == before + 1
