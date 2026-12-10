"""B4.4b: index untuk GET /alerts dari DB + tabel agregat traffic per kelas.

- Indeks tunggal status/severity/attack_class diganti indeks gabungan (kolom, timestamp): filter + urut waktu
  terlayani indeks tanpa temp b-tree. Tambah created_at, confidence (sort), dst_port (top port), flows.predicted_class.
- traffic_class_buckets: jumlah flow per (menit, kelas prediksi) untuk SEMUA flow (termasuk Benign).

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for old in ("ix_alerts_status", "ix_alerts_severity", "ix_alerts_attack_class"):
        op.drop_index(old, table_name="alerts")
    op.create_index("ix_alerts_status_ts", "alerts", ["status", "timestamp"])
    op.create_index("ix_alerts_severity_ts", "alerts", ["severity", "timestamp"])
    op.create_index("ix_alerts_class_ts", "alerts", ["attack_class", "timestamp"])
    op.create_index("ix_alerts_created_at", "alerts", ["created_at"])
    op.create_index("ix_alerts_confidence", "alerts", ["confidence"])
    op.create_index("ix_alerts_dst_port", "alerts", ["dst_port"])
    op.create_index("ix_flows_predicted_class", "flows", ["predicted_class"])
    op.create_table(
        "traffic_class_buckets",
        sa.Column("minute", sa.String(20), primary_key=True),
        sa.Column("attack_class", sa.String(40), primary_key=True),
        sa.Column("flows", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("traffic_class_buckets")
    op.drop_index("ix_flows_predicted_class", table_name="flows")
    for name in (
        "ix_alerts_dst_port",
        "ix_alerts_confidence",
        "ix_alerts_created_at",
        "ix_alerts_class_ts",
        "ix_alerts_severity_ts",
        "ix_alerts_status_ts",
    ):
        op.drop_index(name, table_name="alerts")
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.create_index("ix_alerts_severity", "alerts", ["severity"])
    op.create_index("ix_alerts_attack_class", "alerts", ["attack_class"])
