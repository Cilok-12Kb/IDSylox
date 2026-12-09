"""Lingkungan Alembic. Engine dari app (PRAGMA/WAL sama dengan runtime); logging aplikasi TIDAK ditimpa."""

from __future__ import annotations

from alembic import context

from app.db.models import Base
from app.db.session import get_engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = context.config.attributes.get("engine") or get_engine()
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # SQLite: ALTER lewat batch
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Mode offline tidak didukung; jalankan `alembic upgrade head`.")
run_migrations_online()
