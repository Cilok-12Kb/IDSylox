"""B4.3: bentuk baru chat_messages (thread, lang, flag) dan llm_answer_cache (kunci hash + versi prompt).

Kedua tabel dibuat di 0002 tetapi belum pernah ditulis siapa pun (dipakai mulai B4.3), jadi diganti utuh.

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

UTC_DT = sa.DateTime(timezone=True)


def _str(name: str, n: int, **kw: object) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.String(n), **kw)


def upgrade() -> None:
    op.drop_table("llm_answer_cache")
    op.drop_table("chat_messages")

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        _str("user_id", 36),
        _str("ref_id", 40),  # soft reference ke alert/insiden (tanpa FK)
        _str("author", 10, nullable=False),  # "user" | "assistant"
        sa.Column("content", sa.Text, nullable=False),
        _str("intent", 20),
        _str("lang", 8, nullable=False),
        _str("provider", 20),
        _str("model", 80),
        sa.Column("cached", sa.Boolean, nullable=False),
        sa.Column("fallback", sa.Boolean, nullable=False),
        _str("reason", 40),
        sa.Column("truncated", sa.Boolean, nullable=False),
        sa.Column("out_of_scope_ip", sa.Boolean, nullable=False),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_chat_thread", "chat_messages", ["user_id", "ref_id", "id"])

    op.create_table(
        "llm_answer_cache",
        _str("cache_key", 64, primary_key=True),
        _str("ref_id", 40, nullable=False),
        _str("intent", 20, nullable=False),
        _str("provider", 20, nullable=False),
        _str("model", 80, nullable=False),
        _str("lang", 8, nullable=False),
        _str("prompt_version", 24, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("out_of_scope_ip", sa.Boolean, nullable=False),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.Column("expires_at", UTC_DT, nullable=False),
    )
    op.create_index("ix_cache_expires", "llm_answer_cache", ["expires_at"])
    op.create_index("ix_cache_ref", "llm_answer_cache", ["ref_id"])


def downgrade() -> None:
    op.drop_table("llm_answer_cache")
    op.drop_table("chat_messages")

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        _str("user_id", 36),
        _str("alert_id", 40),
        _str("author", 8, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        _str("intent", 20),
        _str("provider", 20),
        _str("model", 80),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_chat_conv", "chat_messages", ["user_id", "alert_id", "id"])

    op.create_table(
        "llm_answer_cache",
        _str("alert_id", 40, primary_key=True),
        _str("intent", 20, primary_key=True),
        _str("provider", 20, primary_key=True),
        _str("model", 80, primary_key=True),
        _str("lang", 8, primary_key=True),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("out_of_scope_ip", sa.Boolean, nullable=False),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.Column("expires_at", UTC_DT, nullable=False),
    )
    op.create_index("ix_cache_expires", "llm_answer_cache", ["expires_at"])
