"""B4.2: cooldown Gemini di DB (restart, kedaluwarsa tepat, clamp, nilai rusak)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.llm.usage import MAX_COOLDOWN_SEC
from tests.db_helpers import migrated_engine
from tests.test_b32_gemini import _quota
from tests.test_llm_client import FakeModels, _resp
from tests.usage_helpers import T0, Clock, call, client, refused, usage_of


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "c.db")
    yield e
    e.dispose()


def test_cooldown_survives_restart_and_expires_exactly(tmp_path: Path) -> None:
    db, clk = tmp_path / "c2.db", Clock(T0)
    e1 = migrated_engine(db)
    fm = FakeModels([_quota("37s"), _resp("{}")])
    err = refused(client(usage_of(e1, clk), fm))
    assert err.reason == "quota" and err.retry_after == 37.0 and fm.calls == 1
    e1.dispose()

    e2 = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        u2 = usage_of(e2, clk)
        c2 = client(u2, fm)
        clk.advance(seconds=36.5)
        err2 = refused(c2)  # masih cooldown: TIDAK memanggil API
        assert err2.reason == "quota" and err2.retry_after == pytest.approx(0.5)
        assert fm.calls == 1 and u2.used_today("gemini", "m1") == 1  # tidak dihitung
        clk.advance(seconds=0.5)  # tepat di `until` = sudah berakhir
        assert call(c2) == "{}" and fm.calls == 2
    finally:
        e2.dispose()


def test_cooldown_default_when_no_retry_delay_is_utc_wall_clock(engine: Engine) -> None:
    c = client(
        usage_of(engine, Clock(T0)),
        FakeModels([_quota(None)]),
        gemini_quota_cooldown_sec=60.0,
    )
    assert refused(c).retry_after == 60.0
    with engine.connect() as conn:
        raw = conn.execute(text("SELECT until FROM llm_cooldown")).scalar()
    assert str(raw).startswith("2026-12-09 12:01:00")  # waktu UTC, bukan monotonic


def test_cooldown_value_too_far_is_clamped_and_warned(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    clk = Clock(T0)
    u = usage_of(engine, clk)
    far = (T0 + timedelta(days=400)).strftime("%Y-%m-%d %H:%M:%S.%f")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO llm_cooldown (provider,model,until,reason,updated_at) "
                "VALUES ('gemini','m1',:u,'quota','2026-12-09 12:00:00.000000')"
            ),
            {"u": far},
        )
    caplog.set_level("WARNING", logger="idsylox.llm.usage")
    assert u.cooldown_remaining("gemini", "m1") == MAX_COOLDOWN_SEC
    assert any("di-clamp" in m for m in caplog.messages)
    clk.advance(seconds=MAX_COOLDOWN_SEC + 1)  # lewat batas 24 jam: sudah bebas
    assert u.cooldown_remaining("gemini", "m1") is None


def test_unreadable_cooldown_value_is_dropped(
    engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    u = usage_of(engine, Clock(T0))
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO llm_cooldown (provider,model,until,reason,updated_at) "
                "VALUES ('gemini','m1','bukan-tanggal','quota','2026-12-09 12:00:00.000000')"
            )
        )
    caplog.set_level("WARNING", logger="idsylox.llm.usage")
    assert u.cooldown_remaining("gemini", "m1") is None
    assert any("rusak" in m for m in caplog.messages)
    u.acquire("gemini", "m1", 5)  # tidak lagi diblokir


def test_huge_retry_delay_is_capped_at_24h(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    assert u.set_cooldown("gemini", "m1", 10_000_000.0) == MAX_COOLDOWN_SEC
    assert u.cooldown_remaining("gemini", "m1") == MAX_COOLDOWN_SEC


def test_state_is_per_model(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    u.acquire("gemini", "m1", 1)
    u.acquire("gemini", "m2", 1)  # model lain: hitungan sendiri
    u.set_cooldown("gemini", "m1", 30)
    assert u.cooldown_remaining("gemini", "m2") is None
