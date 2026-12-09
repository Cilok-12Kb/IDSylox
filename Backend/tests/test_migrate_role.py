"""Migrasi: kolom users.role dibuang, data user dan password hash tetap, idempoten."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from app.db.migrate import drop_user_role


def test_drop_role_keeps_data(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with engine.begin() as c:
        c.execute(
            text(
                "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) NOT NULL, name VARCHAR(120) NOT NULL,"
                " role VARCHAR(16) NOT NULL, password_hash VARCHAR(255) NOT NULL, created_at DATETIME)"
            )
        )
        c.execute(text("CREATE UNIQUE INDEX ix_users_email ON users (email)"))
        c.execute(
            text(
                "INSERT INTO users VALUES ('u1','a@b.co','A','admin','$argon2id$hash','2026-01-01')"
            )
        )
    assert drop_user_role(engine) is True
    assert "role" not in {c["name"] for c in inspect(engine).get_columns("users")}
    with engine.connect() as c:
        assert c.execute(
            text("SELECT id, email, name, password_hash FROM users")
        ).one() == ("u1", "a@b.co", "A", "$argon2id$hash")
    assert drop_user_role(engine) is False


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
