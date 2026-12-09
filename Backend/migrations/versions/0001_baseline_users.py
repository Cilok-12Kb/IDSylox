"""Baseline: tabel users (idempoten terhadap DB lama).

- DB baru: membuat users.
- DB lama (pra-Alembic): users dibiarkan; kolom `users.role` (bila masih ada) dibuang tanpa
  menyentuh baris atau password_hash. Menggantikan db/migrate.py + scripts/migrate_drop_role.py.

Revision ID: 0001
Revises:
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if "users" not in insp.get_table_names():
        op.create_table(
            "users",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("email", sa.String(255), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)
        return
    if "role" in {c["name"] for c in insp.get_columns("users")}:
        op.execute("ALTER TABLE users DROP COLUMN role")


def downgrade() -> None:
    # Baseline: tabel users tidak dibuang (data akun tidak boleh hilang karena downgrade).
    pass
