"""Helper test DB: DB lama pra-Alembic (users berkolom role), DB sementara dengan migrasi."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from sqlalchemy import Engine

from app.db.migrations import migrate_to_head
from app.db.session import make_engine

OLD_USERS_DDL = (
    "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) NOT NULL, "
    "name VARCHAR(120) NOT NULL, role VARCHAR(16) NOT NULL, "
    "password_hash VARCHAR(255) NOT NULL, created_at DATETIME)"
)


def old_db(path: Path) -> Path:
    """DB lama: hanya tabel users dengan kolom role dan satu baris, tanpa alembic_version."""
    con = sqlite3.connect(str(path))
    con.execute(OLD_USERS_DDL)
    con.execute("CREATE UNIQUE INDEX ix_users_email ON users (email)")
    con.execute(
        "INSERT INTO users VALUES ('u1','a@b.co','A','admin','$argon2id$hash','2026-01-01')"
    )
    con.commit()
    con.close()
    return path


def migrated_engine(path: Path) -> Engine:
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    migrate_to_head(engine)
    return engine
