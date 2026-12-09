"""B4.2: budget harian Gemini di DB (restart, client dibuat ulang, hari LA, atomik, penolakan lokal)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.llm.base import LLMError
from app.llm.usage import quota_day
from tests.db_helpers import migrated_engine
from tests.usage_helpers import T0, Clock, call, client, ok, refused, usage_of


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "u.db")
    yield e
    e.dispose()


def test_budget_survives_engine_close_and_reopen(tmp_path: Path) -> None:
    db, clk = tmp_path / "r.db", Clock(T0)
    e1 = migrated_engine(db)
    fm = ok()
    c1 = client(usage_of(e1, clk), fm, gemini_daily_request_budget=3)
    call(c1)
    call(c1)
    e1.dispose()  # engine ditutup

    e2 = make_engine(f"sqlite:///{db.as_posix()}")  # dibuka ulang = "restart"
    try:
        u2 = usage_of(e2, clk)
        assert u2.used_today("gemini", "m1") == 2
        c2 = client(u2, fm, gemini_daily_request_budget=3)
        call(c2)  # request ke-3
        err = refused(c2)
        assert err.reason == "quota" and err.detail == "daily_budget"
        assert fm.calls == 3
    finally:
        e2.dispose()


def test_budget_survives_client_recreation(engine: Engine) -> None:
    clk, fm = Clock(T0), ok()
    u = usage_of(engine, clk)
    call(client(u, fm, gemini_daily_request_budget=2, gemini_timeout_sec=10))
    # fingerprint berubah (timeout beda) -> client baru, hitungan tetap
    call(client(u, fm, gemini_daily_request_budget=2, gemini_timeout_sec=20))
    last = refused(client(u, fm, gemini_daily_request_budget=2))
    assert last.detail == "daily_budget"
    assert fm.calls == 2 and u.used_today("gemini", "m1") == 2


def test_day_rolls_over_at_los_angeles_midnight_not_utc(engine: Engine) -> None:
    clk = Clock(datetime(2026, 12, 9, 7, 59, 0, tzinfo=UTC))  # 23:59 PST, 08 Des di LA
    assert quota_day(clk.now) == "2026-12-08"
    u, fm = usage_of(engine, clk), ok()
    c = client(u, fm, gemini_daily_request_budget=1)
    call(c)
    assert refused(c).detail == "daily_budget"
    clk.advance(minutes=2)  # 00:01 PST, 09 Des di LA -> hari baru
    assert quota_day(clk.now) == "2026-12-09"
    call(c)
    assert fm.calls == 2 and u.used_today("gemini", "m1") == 1
    assert refused(c).detail == "daily_budget"
    with engine.connect() as conn:
        q = text("SELECT day FROM llm_usage ORDER BY day")
        assert conn.execute(q).scalars().all() == ["2026-12-08", "2026-12-09"]


def test_quota_day_handles_dst_and_naive_time() -> None:
    assert quota_day(datetime(2026, 7, 1, 7, 30, tzinfo=UTC)) == "2026-07-01"  # PDT
    assert quota_day(datetime(2026, 7, 1, 6, 59, tzinfo=UTC)) == "2026-06-30"
    assert quota_day(datetime(2026, 12, 1, 7, 59)) == "2026-11-30"  # naif = UTC


def test_concurrent_requests_never_exceed_budget(engine: Engine) -> None:
    budget, n = 5, 16
    u = usage_of(engine, Clock(T0))
    granted: list[int] = []
    denied: list[int] = []
    errs: list[BaseException] = []
    gate = threading.Barrier(n)

    def run() -> None:
        try:
            gate.wait()
            try:
                u.acquire("gemini", "m1", budget)
                granted.append(1)
            except LLMError:
                denied.append(1)
        except BaseException as exc:  # noqa: BLE001 - dikumpulkan lalu di-assert
            errs.append(exc)

    threads = [threading.Thread(target=run) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not errs, errs
    assert (len(granted), len(denied)) == (budget, n - budget)
    assert u.used_today("gemini", "m1") == budget


def test_locally_refused_requests_do_not_increase_count(engine: Engine) -> None:
    u = usage_of(engine, Clock(T0))
    u.acquire("gemini", "m1", 1)
    for _ in range(5):  # budget habis
        with pytest.raises(LLMError):
            u.acquire("gemini", "m1", 1)
    assert u.used_today("gemini", "m1") == 1
    u.set_cooldown("gemini", "m1", 30)
    for _ in range(5):  # cooldown
        with pytest.raises(LLMError):
            u.acquire("gemini", "m1", 100)
    assert u.used_today("gemini", "m1") == 1
