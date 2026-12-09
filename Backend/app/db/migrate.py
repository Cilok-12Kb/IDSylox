"""Migrasi skema ringan untuk SQLite (proyek ini memakai create_all, bukan Alembic).

`drop_user_role` idempoten: membuang kolom `users.role` bila masih ada. Baris user dan
password_hash tidak disentuh (ALTER TABLE ... DROP COLUMN, SQLite >= 3.35).
"""

from __future__ import annotations

import logging

from sqlalchemy import Engine, inspect, text

logger = logging.getLogger("idsylox.migrate")


def drop_user_role(engine: Engine) -> bool:
    """Kembalikan True bila kolom dibuang, False bila tidak ada yang perlu dilakukan."""
    insp = inspect(engine)
    if "users" not in insp.get_table_names():
        return False
    if "role" not in {c["name"] for c in insp.get_columns("users")}:
        return False
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE users DROP COLUMN role"))
    logger.info("migrasi: kolom users.role dibuang")
    return True
