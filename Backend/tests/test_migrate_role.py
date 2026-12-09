"""Migrasi 0001: DB lama yang masih punya users.role dimigrasi tanpa kehilangan data user.

Menggantikan test db/migrate.py (dihapus). Juga menjaga aturan: tidak ada role/RBAC di kode aplikasi.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect, text

from app.db.migrations import migrate_to_head
from app.db.session import make_engine
from tests.db_helpers import OLD_USERS_DDL, old_db


def test_0001_migrates_old_db_with_role_column_and_keeps_users(
    tmp_path: Path,
) -> None:
    db = old_db(tmp_path / "old.db")
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    try:
        assert "role" in {c["name"] for c in inspect(engine).get_columns("users")}
        migrate_to_head(engine)
        insp = inspect(engine)
        assert "role" not in {c["name"] for c in insp.get_columns("users")}
        with engine.connect() as c:
            assert c.execute(
                text("SELECT id, email, name, password_hash FROM users")
            ).one() == ("u1", "a@b.co", "A", "$argon2id$hash")
        assert "alerts" in insp.get_table_names()
        migrate_to_head(engine)  # idempoten
    finally:
        engine.dispose()


def test_old_ddl_really_has_role() -> None:
    assert "role" in OLD_USERS_DDL


def test_no_role_in_app_code() -> None:
    root = Path(__file__).resolve().parents[1]
    files = [
        *root.joinpath("app").glob("core/*.py"),
        *root.joinpath("app").glob("routers/*.py"),
        root / "app/db/models.py",
        root / "app/schemas/api.py",
        root / "scripts/create_user.py",
    ]
    for f in files:
        assert "role" not in f.read_text(encoding="utf-8").lower(), f
