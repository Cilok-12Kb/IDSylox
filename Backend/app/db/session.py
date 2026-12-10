"""Engine & session SQLAlchemy 2 (SQLite). Satu engine per proses; session per request."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger("idsylox.db")

# journal_mode=WAL: pembaca tidak memblokir penulis. synchronous=NORMAL aman bersama WAL.
SQLITE_PRAGMAS: tuple[tuple[str, str | int], ...] = (
    ("journal_mode", "WAL"),
    ("synchronous", "NORMAL"),
    ("busy_timeout", 5000),
    ("foreign_keys", "ON"),
    ("temp_store", "MEMORY"),
)
BEGIN_MODES = {"DEFERRED", "IMMEDIATE", "EXCLUSIVE"}


def _configure_sqlite(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn: Any, _record: Any) -> None:
        dbapi_conn.isolation_level = None  # BEGIN dikirim manual (lihat _on_begin)
        cur = dbapi_conn.cursor()
        for name, value in SQLITE_PRAGMAS:
            cur.execute(f"PRAGMA {name}={value}")
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn: Any) -> None:
        # Default DEFERRED: sesi baca tidak mengunci. Penulis memakai
        # execution_options(sqlite_begin="IMMEDIATE") agar kunci tulis diambil di awal.
        mode = str(conn.get_execution_options().get("sqlite_begin", "DEFERRED"))
        if mode not in BEGIN_MODES:
            raise ValueError(f"sqlite_begin tidak valid: {mode}")
        conn.exec_driver_sql(f"BEGIN {mode}")


def make_engine(url: str) -> Engine:
    sqlite = url.startswith("sqlite")
    if sqlite and ":memory:" not in url:
        Path(url[len("sqlite:///") :]).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        url, connect_args={"check_same_thread": False} if sqlite else {}
    )
    if sqlite:
        _configure_sqlite(engine)
    return engine


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().sqlalchemy_url)


def init_db() -> None:
    """Terapkan migrasi Alembic sampai head (backup sekali bila DB lama pra-Alembic)."""
    from app.db.migrations import migrate_to_head

    migrate_to_head(get_engine())


def checkpoint_wal() -> None:
    """Checkpoint WAL (TRUNCATE) agar file -wal tidak membesar. Gagal hanya dicatat."""
    engine = get_engine()
    database = engine.url.database
    if engine.dialect.name != "sqlite" or not database or ":memory:" in database:
        return
    raw = engine.raw_connection()
    try:
        raw.cursor().execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception:  # shutdown tidak boleh gagal karena checkpoint
        logger.warning("checkpoint WAL gagal", exc_info=True)
    finally:
        raw.close()


def close_db() -> None:
    """Shutdown: checkpoint WAL lalu tutup semua koneksi. Aman dipanggil berulang."""
    if get_engine.cache_info().currsize == 0:
        return
    checkpoint_wal()
    get_engine().dispose()
    get_engine.cache_clear()


def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session
