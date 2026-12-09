"""Menjalankan migrasi Alembic secara programatik + backup sekali untuk DB pra-Alembic."""

from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine

from app.core.config import BACKEND_DIR

logger = logging.getLogger("idsylox.migrate")
BACKUP_SUFFIX = ".bak-before-b4"


def alembic_config(engine: Engine) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", (BACKEND_DIR / "migrations").as_posix())
    cfg.attributes["engine"] = engine
    return cfg


def sqlite_file(engine: Engine) -> Path | None:
    database = engine.url.database
    if engine.dialect.name != "sqlite" or not database or ":memory:" in database:
        return None
    return Path(database)


def backup_before_migration(db_file: Path) -> Path | None:
    """Backup lewat sqlite3 backup API ke <db>.bak-before-b4, SEKALI saja.

    Hanya untuk DB pra-Alembic yang sudah berisi tabel. Berkas backup yang sudah ada tidak pernah
    ditimpa. Ditulis ke berkas .tmp, diperiksa integrity_check, lalu os.replace (atomik).
    Gagal = exception (migrasi tidak dijalankan).
    """
    dest = db_file.with_name(db_file.name + BACKUP_SUFFIX)
    if not db_file.is_file() or db_file.stat().st_size == 0 or dest.exists():
        return None
    src = sqlite3.connect(str(db_file))
    try:
        tables = {
            r[0]
            for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if not tables or "alembic_version" in tables:
            return None
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.unlink(missing_ok=True)
        dst = sqlite3.connect(str(tmp))
        try:
            src.backup(dst)
            check = dst.execute("PRAGMA integrity_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("backup DB gagal integrity_check")
        except BaseException:
            dst.close()
            tmp.unlink(missing_ok=True)
            raise
        dst.close()
    finally:
        src.close()
    os.replace(tmp, dest)
    logger.info("backup DB sebelum migrasi: %s", dest.name)
    return dest


def migrate_to_head(engine: Engine) -> None:
    db_file = sqlite_file(engine)
    if db_file is not None:
        backup_before_migration(db_file)
    command.upgrade(alembic_config(engine), "head")


def downgrade_to(engine: Engine, revision: str) -> None:
    command.downgrade(alembic_config(engine), revision)
