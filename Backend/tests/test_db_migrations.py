"""B4.0: migrasi Alembic, parity model<->migrasi, PRAGMA, FK, counters."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import counters
from app.db.migrations import downgrade_to, migrate_to_head
from app.db.models import Base
from app.db.session import SQLITE_PRAGMAS
from tests.db_helpers import migrated_engine

NEW_TABLES = {
    "flows",
    "alerts",
    "incidents",
    "incident_alerts",
    "chat_messages",
    "llm_answer_cache",
    "reports",
    "llm_usage",
    "llm_cooldown",
    "counters",
    "traffic_buckets",
    "traffic_class_buckets",
}
USER_ROW = (
    "INSERT INTO users (id,email,name,password_hash,created_at) "
    "VALUES ('u','a@b.co','A','h','2026-01-01')"
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    e = migrated_engine(tmp_path / "fresh.db")
    yield e
    e.dispose()


def test_fresh_db_gets_all_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())
    assert NEW_TABLES | {"users", "alembic_version"} <= tables
    with engine.connect() as c:
        version = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == "0005"


def test_migration_matches_orm_models(engine: Engine) -> None:
    with engine.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c), Base.metadata)
    assert diff == []


def test_downgrade_to_0001_keeps_users(tmp_path: Path) -> None:
    engine = migrated_engine(tmp_path / "d.db")
    try:
        with engine.begin() as c:
            c.execute(text(USER_ROW))
        downgrade_to(engine, "0001")
        assert not (NEW_TABLES & set(inspect(engine).get_table_names()))
        with engine.connect() as c:
            assert c.execute(text("SELECT email FROM users")).scalar() == "a@b.co"
        migrate_to_head(engine)
        assert NEW_TABLES <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_no_role_column_anywhere(engine: Engine) -> None:
    insp = inspect(engine)
    for table in insp.get_table_names():
        assert "role" not in {c["name"] for c in insp.get_columns(table)}, table


def test_pragmas_applied_to_every_connection(engine: Engine) -> None:
    for _ in range(2):  # koneksi berbeda dari pool
        with engine.connect() as c:
            assert str(c.execute(text("PRAGMA journal_mode")).scalar()).lower() == "wal"
            assert c.execute(text("PRAGMA foreign_keys")).scalar() == 1
            assert c.execute(text("PRAGMA busy_timeout")).scalar() == 5000
            assert c.execute(text("PRAGMA synchronous")).scalar() == 1  # NORMAL
    assert ("journal_mode", "WAL") in SQLITE_PRAGMAS


def test_foreign_keys_enforced(engine: Engine) -> None:
    insert = (
        "INSERT INTO alerts (id,flow_id,timestamp,src_ip,dst_ip,src_port,dst_port,"
        "protocol,attack_class,severity,confidence,status,created_at,updated_at) VALUES "
        "('a','no-flow','t','1','2',1,2,'TCP','DoS','high',0.9,'new','2026-01-01','2026-01-01')"
    )
    with pytest.raises(IntegrityError), engine.begin() as c:
        c.execute(text(insert))


def test_user_delete_sets_null_on_chat_messages(engine: Engine) -> None:
    with engine.begin() as c:
        c.execute(text(USER_ROW))
        c.execute(
            text(
                "INSERT INTO chat_messages (user_id,ref_id,author,content,lang,cached,fallback,"
                "truncated,out_of_scope_ip,created_at) "
                "VALUES ('u','alert-1','user','hi','en',0,0,0,0,'2026-01-01')"
            )
        )
    with engine.begin() as c:
        c.execute(text("DELETE FROM users WHERE id='u'"))
    with engine.connect() as c:
        row = c.execute(text("SELECT user_id, content FROM chat_messages")).one()
    assert row == (None, "hi")


def test_begin_mode_option(engine: Engine) -> None:
    with engine.connect().execution_options(sqlite_begin="IMMEDIATE") as c:
        c.execute(text("INSERT INTO counters (name,value) VALUES ('x',1)"))
        c.commit()
    with (
        pytest.raises(ValueError, match="sqlite_begin"),
        engine.connect().execution_options(sqlite_begin="BOGUS") as c,
    ):
        c.execute(text("SELECT 1"))


def test_counters(engine: Engine) -> None:
    with Session(engine) as s:
        assert counters.get_counter(s, "alert_seq") == 0
        assert [counters.next_value(s, "incident_seq") for _ in range(3)] == [1, 2, 3]
        assert counters.set_max(s, "alert_seq", 50) == 50
        assert counters.set_max(s, "alert_seq", 10) == 50  # tidak pernah turun
        s.commit()
    with Session(engine) as s:
        assert counters.get_counter(s, "alert_seq") == 50
        assert counters.get_counter(s, "incident_seq") == 3
