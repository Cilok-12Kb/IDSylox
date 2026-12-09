"""B4.0: backup sebelum migrasi memakai sqlite3 backup API, sekali saja, gagal = migrasi berhenti."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect

from app.db import migrations
from app.db.migrations import BACKUP_SUFFIX, migrate_to_head
from app.db.session import make_engine
from tests.db_helpers import old_db


def _users(path: Path) -> list[tuple[object, ...]]:
    con = sqlite3.connect(str(path))
    try:
        return con.execute("SELECT id, email, role FROM users").fetchall()
    finally:
        con.close()


def test_backup_of_old_db_runs_once(tmp_path: Path) -> None:
    db = old_db(tmp_path / "idsylox.db")
    bak = db.with_name(db.name + BACKUP_SUFFIX)
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        migrate_to_head(engine)
        assert bak.is_file()
        assert _users(bak) == [("u1", "a@b.co", "admin")]  # salinan DB lama utuh
        assert not bak.with_name(bak.name + ".tmp").exists()
        before = bak.read_bytes()
        migrate_to_head(engine)  # sudah ber-alembic_version: tidak ada backup baru
        assert bak.read_bytes() == before
    finally:
        engine.dispose()


def test_backup_uses_sqlite_backup_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    class Spy(sqlite3.Connection):
        def backup(self, *a: object, **k: object) -> None:  # type: ignore[override]
            calls.append("backup")
            super().backup(*a, **k)  # type: ignore[arg-type]

    class FakeSqlite:  # hanya modul `migrations` yang memakai ini; modul sqlite3 asli utuh
        Connection = sqlite3.Connection

        @staticmethod
        def connect(path: str) -> sqlite3.Connection:
            return sqlite3.connect(path, factory=Spy)

    monkeypatch.setattr(migrations, "sqlite3", FakeSqlite)
    db = old_db(tmp_path / "idsylox.db")
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        migrate_to_head(engine)
    finally:
        engine.dispose()
    assert calls == ["backup"]


def test_existing_backup_is_never_overwritten(tmp_path: Path) -> None:
    db = old_db(tmp_path / "idsylox.db")
    bak = db.with_name(db.name + BACKUP_SUFFIX)
    bak.write_bytes(b"jangan ditimpa")
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        migrate_to_head(engine)
        assert bak.read_bytes() == b"jangan ditimpa"
    finally:
        engine.dispose()


def test_fresh_db_makes_no_backup(tmp_path: Path) -> None:
    db = tmp_path / "new.db"
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        migrate_to_head(engine)
        assert not db.with_name(db.name + BACKUP_SUFFIX).exists()
    finally:
        engine.dispose()


def test_backup_failure_blocks_migration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = old_db(tmp_path / "idsylox.db")

    def boom(*_a: object, **_k: object) -> None:
        raise RuntimeError("disk penuh")

    monkeypatch.setattr(migrations, "backup_before_migration", boom)
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        with pytest.raises(RuntimeError, match="disk penuh"):
            migrate_to_head(engine)
        insp = inspect(engine)
        assert "alembic_version" not in insp.get_table_names()
        assert "role" in {c["name"] for c in insp.get_columns("users")}
    finally:
        engine.dispose()
