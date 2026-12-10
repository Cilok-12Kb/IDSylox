"""B4.4a lewat app replay sungguhan: alert bertahan restart, ID berlanjut, status bertahan, ring tidak hapus alert."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.main import create_app
from tests.conftest import ADMIN, ORIGIN


def login(c: TestClient) -> None:
    r = c.post(
        "/api/auth/login",
        json={"email": ADMIN[0], "password": ADMIN[1], "remember": False},
        headers=ORIGIN,
    )
    assert r.status_code == 200


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("ALERT_RETENTION_DAYS", "0")
    monkeypatch.setenv("ALERT_MAX_ROWS", "0")
    get_settings.cache_clear()
    with get_engine().begin() as c:
        for t in ("alerts", "flows"):
            c.execute(text(f"DELETE FROM {t}"))
        c.execute(text("DELETE FROM counters WHERE name IN ('alert_seq','flow_seq')"))
    try:
        yield
    finally:
        get_settings.cache_clear()


def run_once() -> list[dict[str, Any]]:
    """Satu 'proses' aplikasi: start, ambil alert, tutup (flush + checkpoint)."""
    with TestClient(create_app()) as c:
        login(c)
        # Cache memori store (API dibatasi 100 per halaman; paginasi dari DB = B4.4b)
        return [dict(a) for a in c.app.state.store.alerts]  # type: ignore[attr-defined,no-any-return]


def test_alerts_survive_restart_and_ids_continue(env: None) -> None:
    first = run_once()
    assert first
    with get_engine().connect() as c:
        stored = c.execute(text("SELECT COUNT(*) FROM alerts")).scalar()
        flows = c.execute(text("SELECT COUNT(*) FROM flows")).scalar()
    assert stored == flows == len(first)  # flush saat shutdown: tidak ada yang hilang
    top = max(int(a["id"].split("-")[1]) for a in first)

    second = run_once()  # "restart"
    ids2 = {a["id"] for a in second}
    assert {a["id"] for a in first} <= ids2  # alert lama muncul lagi dengan ID sama
    new = ids2 - {a["id"] for a in first}
    assert new and all(
        int(i.split("-")[1]) > top for i in new
    )  # ID baru lanjut, tidak bentrok


def test_alert_status_survives_restart(env: None) -> None:
    with TestClient(create_app()) as c:
        login(c)
        aid = c.get("/api/alerts?pageSize=1").json()["items"][0]["id"]
        r = c.patch(
            f"/api/alerts/{aid}", json={"status": "investigating"}, headers=ORIGIN
        )
        assert r.status_code == 200 and r.json()["status"] == "investigating"
    with get_engine().connect() as conn:
        row = conn.execute(
            text("SELECT status, status_updated_by FROM alerts WHERE id=:i"), {"i": aid}
        ).one()
    assert row[0] == "investigating" and row[1] is not None
    with TestClient(create_app()) as c2:
        login(c2)
        assert c2.get(f"/api/alerts/{aid}").json()["alert"]["status"] == "investigating"
        listed = {
            a["id"]: a for a in c2.get("/api/alerts?pageSize=100").json()["items"]
        }
        assert listed[aid]["status"] == "investigating"


def test_ring_overflow_does_not_delete_alerts(
    env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.replay_store.RING_SIZE", 10)
    with TestClient(create_app()) as c:
        login(c)
        store = c.app.state.store  # type: ignore[attr-defined]
        assert len(store.flows) <= 10  # ring penuh (prefill 60 flow)
        in_memory = len(store.alerts)
        assert in_memory > 0
    with get_engine().connect() as conn:
        stored = conn.execute(text("SELECT COUNT(*) FROM alerts")).scalar()
    assert (
        stored is not None and stored >= in_memory
    )  # alert di luar ring tetap tersimpan
