"""B4.3: riwayat chat di DB: bertahan restart, thread per user, batas konteks, fallback/cache tidak jadi konteks."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.llm.history import TurnMeta
from tests.b43_helpers import Clock, chat_of
from tests.db_helpers import migrated_engine

USERS = (
    "INSERT INTO users (id,email,name,password_hash,created_at) VALUES "
    "('A','a@x.co','A','h','2026-01-01'),('B','b@x.co','B','h','2026-01-01')"
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "h.db")
    with e.begin() as c:
        c.execute(text(USERS))
    yield e
    e.dispose()


def meta(**kw: object) -> TurnMeta:
    base: dict[str, object] = {
        "intent": "explain",
        "lang": "en",
        "provider": "fake",
        "model": "m",
    }
    base.update(kw)
    return TurnMeta(**base)  # type: ignore[arg-type]


def test_history_survives_engine_close_and_reopen(tmp_path: Path) -> None:
    db = tmp_path / "r.db"
    e1 = migrated_engine(db)
    with e1.begin() as c:
        c.execute(text(USERS))
    s1 = chat_of(e1, Clock())
    s1.add_turn("A", "alert-1", "q1", "a1", meta())
    s1.add_turn("A", "alert-1", "q2", "a2", meta())
    e1.dispose()
    e2 = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        got = chat_of(e2).get("A", "alert-1")
        assert [(t.role, t.text) for t in got] == [
            ("user", "q1"),
            ("model", "a1"),
            ("user", "q2"),
            ("model", "a2"),
        ]
    finally:
        e2.dispose()


def test_thread_is_per_user_and_per_alert(engine: Engine) -> None:
    s = chat_of(engine)
    s.add_turn("A", "alert-1", "qa", "aa", meta())
    s.add_turn("A", "alert-2", "qa2", "aa2", meta())
    s.add_turn("B", "alert-1", "qb", "ab", meta())
    assert [t.text for t in s.get("A", "alert-1")] == ["qa", "aa"]
    assert [t.text for t in s.get("B", "alert-1")] == ["qb", "ab"]
    assert [t.text for t in s.get("A", "alert-2")] == ["qa2", "aa2"]
    assert s.get("nobody", "alert-1") == [] and s.get("A", "alert-9") == []


def test_user_a_cannot_read_user_b_thread_via_page(engine: Engine) -> None:
    s = chat_of(engine)
    s.add_turn("B", "alert-1", "rahasia B", "jawab B", meta())
    rows, more = s.page("A", "alert-1")
    assert rows == [] and more is False
    rows_b, _ = s.page("B", "alert-1")
    assert [m.content for m in rows_b] == ["rahasia B", "jawab B"]


def test_chat_without_alert_has_its_own_thread(engine: Engine) -> None:
    s = chat_of(engine)
    s.add_turn("A", None, "umum", "jawab", meta())
    s.add_turn("A", "alert-1", "khusus", "jawab", meta())
    assert [t.text for t in s.get("A", None)] == ["umum", "jawab"]
    assert [t.text for t in s.get("A", "")] == ["umum", "jawab"]


def test_llm_context_is_truncated_to_max_turns(engine: Engine) -> None:
    s = chat_of(engine)
    for i in range(13):
        s.add_turn("A", "alert-1", f"q{i}", f"a{i}", meta())
    got = s.get("A", "alert-1", 10)
    assert len(got) == 20 and got[0].text == "q3" and got[-1].text == "a12"
    assert len(s.get("A", "alert-1", 6)) == 12  # batas Ollama
    assert len(s.get("A", "alert-1", 0)) == 0
    assert len(s.get("A", "alert-1")) == 20  # default = 10 giliran, tidak diperbesar


def test_fallback_and_cached_turns_are_shown_but_not_sent_to_llm(
    engine: Engine,
) -> None:
    s = chat_of(engine)
    s.add_turn("A", "alert-1", "q1", "jawaban llm", meta())
    s.add_turn("A", "alert-1", "q2", "template", meta(fallback=True, reason="disabled"))
    s.add_turn("A", "alert-1", "q3", "dari cache", meta(cached=True))
    assert [t.text for t in s.get("A", "alert-1")] == ["q1", "jawaban llm"]
    rows, _ = s.page("A", "alert-1")
    assert len(rows) == 6  # semuanya tampil di riwayat
    fb = next(m for m in rows if m.content == "template")
    assert fb.fallback and fb.reason == "disabled" and fb.provider == "fake"
    assert next(m for m in rows if m.content == "dari cache").cached
