"""Skema persistensi B4: flows, alerts, incidents, chat, cache, reports, usage, counters, traffic.

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UTC_DT = sa.DateTime(timezone=True)


def _str(name: str, n: int, **kw: object) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.String(n), **kw)


def _flows_incidents() -> None:
    op.create_table(
        "flows",
        _str("id", 40, primary_key=True),
        _str("timestamp", 32, nullable=False),
        _str("src_ip", 45, nullable=False),
        _str("dst_ip", 45, nullable=False),
        sa.Column("src_port", sa.Integer, nullable=False),
        sa.Column("dst_port", sa.Integer, nullable=False),
        _str("protocol", 16, nullable=False),
        _str("l7_proto", 32, nullable=False),
        sa.Column("in_bytes", sa.Integer, nullable=False),
        sa.Column("out_bytes", sa.Integer, nullable=False),
        sa.Column("in_pkts", sa.Integer, nullable=False),
        sa.Column("out_pkts", sa.Integer, nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=False),
        _str("predicted_class", 40, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        _str("source", 16, nullable=False),
        _str("ground_truth", 40),
        sa.Column("raw_json", sa.Text, nullable=False),
        sa.Column("probabilities_json", sa.Text, nullable=False),
        sa.Column("warnings_json", sa.Text, nullable=False),
        _str("model_sha256", 64),
        sa.Column("created_at", UTC_DT, nullable=False),
    )
    op.create_index("ix_flows_timestamp", "flows", ["timestamp"])
    op.create_index("ix_flows_src_ip", "flows", ["src_ip"])

    op.create_table(
        "incidents",
        _str("id", 40, primary_key=True),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        _str("attack_class", 40, nullable=False),
        _str("severity", 16, nullable=False),
        _str("status", 20, nullable=False),
        _str("src_ip", 45, nullable=False),
        _str("dst_ip", 45, nullable=False),
        _str("started_at", 32, nullable=False),
        _str("ended_at", 32, nullable=False),
        sa.Column("alert_count", sa.Integer, nullable=False),
        sa.Column("mitre_json", sa.Text, nullable=False),
        _str("source", 20, nullable=False),
        sa.Column("report", sa.Text),
        sa.Column("report_data_json", sa.Text),
        sa.Column("report_meta_json", sa.Text),
        _str("latest_report_id", 20),
        _str("created_by_user_id", 36),
        _str("updated_by_user_id", 36),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.Column("updated_at", UTC_DT, nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
    )
    op.create_index("ix_incidents_status", "incidents", ["status"])
    op.create_index("ix_incidents_started_at", "incidents", ["started_at"])
    op.create_index("ix_incidents_source", "incidents", ["source"])


def _alerts() -> None:
    op.create_table(
        "alerts",
        _str("id", 40, primary_key=True),
        _str("flow_id", 40, nullable=False),
        _str("timestamp", 32, nullable=False),
        _str("src_ip", 45, nullable=False),
        _str("dst_ip", 45, nullable=False),
        sa.Column("src_port", sa.Integer, nullable=False),
        sa.Column("dst_port", sa.Integer, nullable=False),
        _str("protocol", 16, nullable=False),
        _str("attack_class", 40, nullable=False),
        _str("severity", 16, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        _str("status", 20, nullable=False),
        _str("incident_id", 40),
        _str("status_updated_by", 36),
        sa.Column("created_at", UTC_DT, nullable=False),
        sa.Column("updated_at", UTC_DT, nullable=False),
        sa.ForeignKeyConstraint(["flow_id"], ["flows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["status_updated_by"], ["users.id"], ondelete="SET NULL"
        ),
    )
    for col in (
        "timestamp",
        "status",
        "severity",
        "attack_class",
        "src_ip",
        "incident_id",
        "flow_id",
    ):
        op.create_index(f"ix_alerts_{col}", "alerts", [col])

    op.create_table(
        "incident_alerts",
        _str("incident_id", 40, primary_key=True),
        _str("alert_id", 40, primary_key=True),
        sa.Column("position", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_incident_alerts_alert_id", "incident_alerts", ["alert_id"])


def _chat_cache_reports() -> None:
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

    op.create_table(
        "reports",
        _str("report_id", 20, primary_key=True),
        _str("incident_id", 40, nullable=False),
        _str("alert_id", 40),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created_at", UTC_DT, nullable=False),
        _str("created_by_user_id", 36),
        _str("created_by_name", 120, nullable=False),
        _str("provider", 20),
        _str("model", 80),
        sa.Column("ai_generated", sa.Boolean, nullable=False),
        _str("fallback_reason", 40),
        _str("severity", 16, nullable=False),
        _str("predicted_class", 40, nullable=False),
        _str("language", 8, nullable=False),
        _str("sha256", 64, nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        _str("file_name", 80, nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.UniqueConstraint(
            "incident_id", "version", name="uq_reports_incident_version"
        ),
        sa.UniqueConstraint("file_name", name="uq_reports_file_name"),
    )
    op.create_index("ix_reports_created_at", "reports", ["created_at"])
    op.create_index("ix_reports_incident_id", "reports", ["incident_id"])


def _state_tables() -> None:
    op.create_table(
        "llm_usage",
        _str("provider", 20, primary_key=True),
        _str("model", 80, primary_key=True),
        _str("day", 10, primary_key=True),
        sa.Column("requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("updated_at", UTC_DT, nullable=False),
    )
    op.create_table(
        "llm_cooldown",
        _str("provider", 20, primary_key=True),
        _str("model", 80, primary_key=True),
        sa.Column("until", UTC_DT, nullable=False),
        _str("reason", 40),
        sa.Column("updated_at", UTC_DT, nullable=False),
    )
    op.create_table(
        "counters",
        _str("name", 64, primary_key=True),
        sa.Column("value", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "traffic_buckets",
        _str("minute", 20, primary_key=True),
        sa.Column("benign", sa.Integer, nullable=False, server_default="0"),
        sa.Column("malicious", sa.Integer, nullable=False, server_default="0"),
        sa.Column("bytes_total", sa.Integer, nullable=False, server_default="0"),
        sa.Column("alerts", sa.Integer, nullable=False, server_default="0"),
    )


def upgrade() -> None:
    _flows_incidents()
    _alerts()
    _chat_cache_reports()
    _state_tables()


def downgrade() -> None:
    for table in (
        "traffic_buckets",
        "counters",
        "llm_cooldown",
        "llm_usage",
        "reports",
        "llm_answer_cache",
        "chat_messages",
        "incident_alerts",
        "alerts",
        "incidents",
        "flows",
    ):
        op.drop_table(table)
