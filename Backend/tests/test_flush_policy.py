"""B4.5 perbaikan: flush paksa hanya bila antrean tidak kosong; feeder/dashboard berkala tidak memaksa flush."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.core.config import get_settings
from app.main import create_app
from app.services.alert_writer import AlertWriter
from tests.b44_helpers import Tick, count, make_record, sf_of
from tests.db_helpers import migrated_engine
from tests.test_alert_persistence_api import login


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "f.db")
    yield e
    e.dispose()


def counting(w: AlertWriter) -> list[int]:
    calls: list[int] = []
    real = w.flush_now

    async def spy() -> int:
        calls.append(1)
        return await real()

    w.flush_now = spy  # type: ignore[method-assign]
    return calls


def test_flush_if_pending_does_nothing_when_the_queue_is_empty(engine: Engine) -> None:
    async def go() -> None:
        w = AlertWriter(
            session_factory=sf_of(engine),
            batch_size=1000,
            interval=3600.0,
            clock=Tick(),
        )
        calls = counting(w)
        w.start()
        assert (
            await w.flush_if_pending() == 0 and calls == []
        )  # kosong: tidak ada flush
        await w.put(make_record(1))
        assert w.has_pending is True
        assert await w.flush_if_pending() == 1 and calls == [1]  # ada isi: flush
        assert w.has_pending is False
        assert await w.flush_if_pending() == 0 and calls == [1]  # kosong lagi
        await w.stop()
        assert count(engine, "alerts") == 1

    asyncio.run(go())


def test_set_status_flushes_only_when_the_alert_is_still_queued(engine: Engine) -> None:
    async def go() -> None:
        w = AlertWriter(
            session_factory=sf_of(engine),
            batch_size=1000,
            interval=3600.0,
            clock=Tick(),
        )
        w.start()
        await w.put(make_record(1))
        calls = counting(w)
        assert await w.set_status("alert-0001", "resolved", None) is True
        assert calls == [1]  # masih di antrean: flush diperlukan
        assert await w.set_status("alert-0001", "investigating", None) is True
        assert calls == [1]  # sudah di DB: tidak flush lagi
        await w.stop()

    asyncio.run(go())


def test_repeated_dashboard_calls_do_not_flush_with_an_empty_queue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("REPLAY_RESET_ON_START", "true")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            login(c)
            writer: Any = c.app.state.alert_writer  # type: ignore[attr-defined]
            c.portal.call(writer.flush_now)  # kosongkan antrean
            calls = counting(writer)
            for _ in range(5):
                assert c.get("/api/dashboard").status_code == 200
                assert c.get("/api/alerts?pageSize=5").status_code == 200
            assert calls == []  # antrean kosong: tidak ada flush paksa
    finally:
        get_settings.cache_clear()


def test_feeder_step_never_forces_a_flush(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("REPLAY_RESET_ON_START", "true")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            login(c)
            writer: Any = c.app.state.alert_writer  # type: ignore[attr-defined]
            calls = counting(writer)
            for _ in range(3):
                c.portal.call(c.app.state.feeder.step)  # type: ignore[attr-defined]
            assert (
                calls == []
            )  # WS/dashboard berkala: keterlambatan <= 1 dtk diterima, tanpa flush paksa
    finally:
        get_settings.cache_clear()
