"""B4.4b end-to-end: restart melanjutkan replay tanpa alert dobel; reset; CSV berganti."""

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


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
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
        yield csv
    finally:
        get_settings.cache_clear()


def scalar(sql: str) -> Any:
    with get_engine().connect() as c:
        return c.execute(text(sql)).scalar()


def cursor() -> int:
    return int(scalar("SELECT value FROM counters WHERE name='replay_cursor'") or 0)


def boot() -> tuple[int, int]:
    """Satu proses: start lalu stop. Mengembalikan (posisi tersimpan, jumlah alert) sesudah shutdown."""
    with TestClient(create_app()) as c:
        login(c)
    return cursor(), int(scalar("SELECT COUNT(*) FROM alerts"))


def test_restart_resumes_without_duplicate_alerts(env: Path) -> None:
    pos1, alerts1 = boot()
    assert pos1 == 60 and alerts1 > 0  # prefill 60 baris, posisi = 60
    assert scalar("SELECT COUNT(DISTINCT flow_id) FROM alerts") == alerts1
    pos2, alerts2 = boot()  # restart: TANPA prefill ulang
    assert (pos2, alerts2) == (
        60,
        alerts1,
    )  # tidak ada baris diproses ulang, tidak ada alert dobel
    assert scalar("SELECT COUNT(*) FROM flows") == alerts1


def test_position_advances_with_live_steps_and_is_resumed(env: Path) -> None:
    with TestClient(create_app()) as c:
        login(c)
        feeder = c.app.state.feeder  # type: ignore[attr-defined]
        for _ in range(
            3
        ):  # tiga langkah feeder manual (interval 50 dtk tidak berjalan di test)
            c.portal.call(feeder.step)
        c.portal.call(c.app.state.alert_writer.flush_now)  # type: ignore[attr-defined]
        assert cursor() == 63
    assert boot()[0] == 63  # dilanjutkan, tidak kembali ke 60


def test_reset_on_start_restarts_from_zero_with_ids_continuing(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    boot()
    top = int(scalar("SELECT value FROM counters WHERE name='alert_seq'"))
    monkeypatch.setenv("REPLAY_RESET_ON_START", "true")
    get_settings.cache_clear()
    pos, alerts = boot()
    assert pos == 60  # mulai dari 0 lalu prefill 60 lagi
    assert (
        int(scalar("SELECT value FROM counters WHERE name='alert_seq'")) > top
    )  # ID tidak reset
    assert alerts > 0 and scalar("SELECT COUNT(DISTINCT id) FROM alerts") == alerts


def test_changed_csv_restarts_from_the_beginning(env: Path) -> None:
    boot()
    with env.open("a", encoding="utf-8") as fh:  # file berubah (ukuran/hash)
        fh.write("\n")
    before = int(scalar("SELECT COUNT(*) FROM alerts"))
    pos, after = boot()
    assert pos == 60 and after > before  # posisi lama diabaikan; mulai lagi + prefill
