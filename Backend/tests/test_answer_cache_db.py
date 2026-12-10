"""B4.3: cache jawaban LLM di DB: kunci, TTL (jam disuntik), restart, pemisahan bahasa/model/versi prompt."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from app.db.session import make_engine
from app.llm import prompts
from app.llm.cache import make_cache_key, normalize_question
from tests.b43_helpers import Clock, cache_of, put
from tests.db_helpers import migrated_engine


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "c.db")
    yield e
    e.dispose()


def key(**over: object) -> str:
    args: dict[str, object] = {
        "intent": "explain",
        "ref_id": "alert-1",
        "lang": "en",
        "provider": "fake",
        "model": "m",
    }
    args.update(over)
    return make_cache_key(**args)  # type: ignore[arg-type]


def test_hit_survives_engine_close_and_reopen_within_ttl(tmp_path: Path) -> None:
    db, clk = tmp_path / "r.db", Clock()
    e1 = migrated_engine(db)
    put(cache_of(e1, clk), key(), "tersimpan")
    e1.dispose()  # engine ditutup
    e2 = make_engine(f"sqlite:///{db.as_posix()}")  # dibuka ulang
    try:
        clk.advance(minutes=14, seconds=59)
        hit = cache_of(e2, clk).get(key())
        assert hit is not None and hit.text == "tersimpan"
    finally:
        e2.dispose()


def test_miss_after_ttl_and_expired_rows_are_purged_on_write(engine: Engine) -> None:
    clk = Clock()
    c = cache_of(engine, clk)
    put(c, key(), "lama")
    clk.advance(minutes=15)  # tepat di expires_at = sudah kedaluwarsa
    assert c.get(key()) is None
    assert c.count() == 1  # diabaikan saat baca, belum dihapus
    put(c, key(intent="mitigate"), "baru", intent="mitigate")  # menulis membersihkan
    assert c.count() == 1 and c.get(key(intent="mitigate")) is not None


def test_ttl_is_utc_wall_clock_in_db(engine: Engine) -> None:
    c = cache_of(engine, Clock())
    put(c, key())
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT created_at, expires_at FROM llm_answer_cache")
        ).one()
    assert str(row[0]).startswith("2026-12-09 12:00:00")
    assert str(row[1]).startswith("2026-12-09 12:15:00")


def test_english_answer_is_not_used_for_indonesian(engine: Engine) -> None:
    c = cache_of(engine, Clock())
    put(c, key(lang="en"), "english", lang="en")
    assert c.get(key(lang="id")) is None
    assert c.get(key(lang="en")) is not None


def test_model_provider_alert_intent_are_part_of_the_key(engine: Engine) -> None:
    c = cache_of(engine, Clock())
    put(c, key(), "x")
    for over in (
        {"model": "m2"},
        {"provider": "gemini"},
        {"ref_id": "alert-2"},
        {"intent": "mitigate"},
    ):
        assert c.get(key(**over)) is None, over


def test_changing_prompt_version_misses(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = cache_of(engine, Clock())
    put(c, key(), "x")
    assert c.get(key()) is not None
    monkeypatch.setattr(prompts, "PROMPT_VERSION", prompts.PROMPT_VERSION + "-next")
    assert c.get(key()) is None


def test_free_intent_key_includes_normalized_question_others_do_not() -> None:
    assert normalize_question("  Apa  ITU? ") == normalize_question("apa itu?")
    assert key(intent="free", question="Apa  itu?") == key(
        intent="free", question="apa itu?"
    )
    assert key(intent="free", question="a") != key(intent="free", question="b")
    assert key(intent="explain", question="a") == key(intent="explain", question="b")


def test_only_cacheable_intents_and_nonblank_text_are_written(engine: Engine) -> None:
    c = cache_of(engine, Clock())
    put(c, key(intent="free", question="q"), "x", intent="free")
    put(c, key(), "   ")
    assert c.count() == 0


def test_regenerate_overwrites_the_entry(engine: Engine) -> None:
    clk = Clock()
    c = cache_of(engine, clk)
    put(c, key(), "versi 1")
    clk.advance(minutes=10)
    put(c, key(), "versi 2")  # menimpa dan memperpanjang TTL
    clk.advance(minutes=10)
    hit = c.get(key())
    assert c.count() == 1 and hit is not None and hit.text == "versi 2"


def test_cache_is_shared_between_accounts(engine: Engine) -> None:
    c = cache_of(engine, Clock())
    put(c, key(), "bersama")
    with engine.connect() as conn:
        cols = {r[1] for r in conn.execute(text("PRAGMA table_info(llm_answer_cache)"))}
    assert not any(
        "user" in col for col in cols
    )  # tidak ada dimensi pengguna di kunci/tabel
    assert key() == key()


def test_key_is_a_hash_without_raw_inputs() -> None:
    k = key(intent="free", question="rahasia pertanyaan")
    assert len(k) == 64 and "rahasia" not in k and "alert-1" not in k
