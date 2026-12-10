"""B4.3: riwayat chat di DB: regenerate, metadata, paginasi, batas thread, hapus user."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.llm.history import MAX_ROWS_PER_THREAD, TurnMeta
from tests.b43_helpers import Clock, chat_of
from tests.db_helpers import migrated_engine

USERS = (
    "INSERT INTO users (id,email,name,password_hash,created_at) VALUES "
    "('A','a@x.co','A','h','2026-01-01'),('B','b@x.co','B','h','2026-01-01')"
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "p.db")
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


def test_regenerate_marks_the_previous_pair_superseded_instead_of_deleting(
    engine: Engine,
) -> None:
    s = chat_of(engine)
    s.add_turn("A", "alert-1", "jelaskan", "lama", meta())
    s.add_turn("A", "alert-1", "lain", "x", meta(intent="free"))
    s.add_turn("A", "alert-1", "jelaskan", "baru", meta(), regenerate=True)
    assert [t.text for t in s.get("A", "alert-1")] == ["lain", "x", "jelaskan", "baru"]
    shown = [m.content for m in s.page("A", "alert-1")[0]]
    assert shown == ["lain", "x", "jelaskan", "baru"]  # default: hanya versi terbaru
    everything, _ = s.page("A", "alert-1", include_superseded=True)
    assert [m.content for m in everything] == [
        "jelaskan",
        "lama",
        "lain",
        "x",
        "jelaskan",
        "baru",
    ]
    assert [m.content for m in everything if m.superseded] == ["jelaskan", "lama"]
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM chat_messages")).scalar() == 6


def test_regenerate_twice_keeps_every_old_version(engine: Engine) -> None:
    s = chat_of(engine)
    s.add_turn("A", "alert-1", "q", "v1", meta())
    s.add_turn("A", "alert-1", "q", "v2", meta(), regenerate=True)
    s.add_turn("A", "alert-1", "q", "v3", meta(), regenerate=True)
    assert [t.text for t in s.get("A", "alert-1")] == ["q", "v3"]
    rows, _ = s.page("A", "alert-1", include_superseded=True)
    bots = [m for m in rows if m.author == "assistant"]
    assert [m.content for m in bots] == ["v1", "v2", "v3"]
    assert [m.superseded for m in bots] == [True, True, False]


def test_superseded_rows_still_count_toward_the_thread_cap(engine: Engine) -> None:
    s = chat_of(engine)
    for i in range(MAX_ROWS_PER_THREAD // 2 + 20):
        s.add_turn("A", "alert-1", "q", f"a{i}", meta(), regenerate=i > 0)
    with engine.connect() as c:
        total = c.execute(text("SELECT COUNT(*) FROM chat_messages")).scalar()
    assert total == MAX_ROWS_PER_THREAD  # superseded terhitung sebagai pesan biasa


def test_metadata_is_stored(engine: Engine) -> None:
    s = chat_of(engine, Clock())
    s.add_turn(
        "A",
        "alert-1",
        "q",
        "a",
        meta(lang="id", truncated=True, out_of_scope_ip=True, intent="mitigate"),
    )
    rows, _ = s.page("A", "alert-1")
    user, bot = rows
    assert (user.author, bot.author) == ("user", "assistant")
    assert bot.lang == "id" and bot.intent == "mitigate" and bot.model == "m"
    assert bot.truncated and bot.out_of_scope_ip and user.provider is None
    assert bot.created_at.isoformat().startswith("2026-12-09T12:00:00")


def test_pagination_returns_oldest_first_and_has_more(engine: Engine) -> None:
    s = chat_of(engine)
    for i in range(6):
        s.add_turn("A", "alert-1", f"q{i}", f"a{i}", meta())
    newest, more = s.page("A", "alert-1", limit=4)
    assert more is True and [m.content for m in newest] == ["q4", "a4", "q5", "a5"]
    older, more2 = s.page("A", "alert-1", limit=4, before=newest[0].id)
    assert more2 is True and [m.content for m in older] == ["q2", "a2", "q3", "a3"]
    oldest, more3 = s.page("A", "alert-1", limit=50, before=older[0].id)
    assert more3 is False and [m.content for m in oldest] == ["q0", "a0", "q1", "a1"]
    assert len(s.page("A", "alert-1", limit=10_000)[0]) == 12  # dibatasi PAGE_MAX


def test_thread_is_capped(engine: Engine) -> None:
    s = chat_of(engine)
    last = MAX_ROWS_PER_THREAD // 2 + 9
    for i in range(last + 1):
        s.add_turn("A", "alert-1", f"q{i}", f"a{i}", meta())
    rows, _ = s.page("A", "alert-1", limit=100)
    with engine.connect() as c:
        total = c.execute(text("SELECT COUNT(*) FROM chat_messages")).scalar()
    assert total == MAX_ROWS_PER_THREAD and rows[-1].content == f"a{last}"


def test_deleting_user_keeps_rows_but_unreadable_by_others(engine: Engine) -> None:
    s = chat_of(engine)
    s.add_turn("A", "alert-1", "q", "a", meta())
    with engine.begin() as c:
        c.execute(text("DELETE FROM users WHERE id='A'"))
    assert s.get("A", "alert-1") == [] and s.get("B", "alert-1") == []
    with engine.connect() as c:
        q = text("SELECT COUNT(*) FROM chat_messages WHERE user_id IS NULL")
        assert c.execute(q).scalar() == 2
