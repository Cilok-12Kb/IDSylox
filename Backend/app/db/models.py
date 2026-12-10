"""Model ORM. Skema berversi lewat Alembic (migrations/); jangan memakai create_all."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

FK_USER = "users.id"


class UTCDateTime(TypeDecorator[datetime]):
    """DateTime yang selalu UTC. SQLite membuang tz, jadi nilai naif dibaca sebagai UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def process_result_value(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return (
            value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        )


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class Flow(Base):
    """Hanya flow yang memicu alert. Tanpa BLOB fitur: fitur dihitung ulang dari raw_json."""

    __tablename__ = "flows"
    __table_args__ = (
        Index("ix_flows_timestamp", "timestamp"),
        Index("ix_flows_src_ip", "src_ip"),
        Index("ix_flows_predicted_class", "predicted_class"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(32))
    src_ip: Mapped[str] = mapped_column(String(45))
    dst_ip: Mapped[str] = mapped_column(String(45))
    src_port: Mapped[int] = mapped_column(Integer)
    dst_port: Mapped[int] = mapped_column(Integer)
    protocol: Mapped[str] = mapped_column(String(16))
    l7_proto: Mapped[str] = mapped_column(String(32))
    in_bytes: Mapped[int] = mapped_column(Integer)
    out_bytes: Mapped[int] = mapped_column(Integer)
    in_pkts: Mapped[int] = mapped_column(Integer)
    out_pkts: Mapped[int] = mapped_column(Integer)
    duration_ms: Mapped[int] = mapped_column(Integer)
    predicted_class: Mapped[str] = mapped_column(String(40))
    confidence: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(16))
    # Hanya untuk UI dan blok evaluasi deterministik PDF. TIDAK PERNAH ke LLM, cache, atau chat.
    ground_truth: Mapped[str | None] = mapped_column(String(40), nullable=True)
    raw_json: Mapped[str] = mapped_column(Text)
    probabilities_json: Mapped[str] = mapped_column(Text)
    warnings_json: Mapped[str] = mapped_column(Text)
    model_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_status", "status"),
        Index("ix_incidents_started_at", "started_at"),
        Index("ix_incidents_source", "source"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    attack_class: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(20), default="open")
    src_ip: Mapped[str] = mapped_column(String(45))
    dst_ip: Mapped[str] = mapped_column(String(45))
    started_at: Mapped[str] = mapped_column(String(32))
    ended_at: Mapped[str] = mapped_column(String(32))
    alert_count: Mapped[int] = mapped_column(Integer)
    mitre_json: Mapped[str] = mapped_column(Text, default="[]")
    source: Mapped[str] = mapped_column(String(20))
    report: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_data_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_meta_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    latest_report_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(FK_USER, ondelete="SET NULL"), nullable=True
    )
    updated_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(FK_USER, ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_timestamp", "timestamp"),
        Index("ix_alerts_status_ts", "status", "timestamp"),
        Index("ix_alerts_severity_ts", "severity", "timestamp"),
        Index("ix_alerts_class_ts", "attack_class", "timestamp"),
        Index("ix_alerts_created_at", "created_at"),
        Index("ix_alerts_confidence", "confidence"),
        Index("ix_alerts_dst_port", "dst_port"),
        Index("ix_alerts_src_ip", "src_ip"),
        Index("ix_alerts_incident_id", "incident_id"),
        Index("ix_alerts_flow_id", "flow_id"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    flow_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("flows.id", ondelete="CASCADE")
    )
    timestamp: Mapped[str] = mapped_column(String(32))
    src_ip: Mapped[str] = mapped_column(String(45))
    dst_ip: Mapped[str] = mapped_column(String(45))
    src_port: Mapped[int] = mapped_column(Integer)
    dst_port: Mapped[int] = mapped_column(Integer)
    protocol: Mapped[str] = mapped_column(String(16))
    attack_class: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="new")
    incident_id: Mapped[str | None] = mapped_column(
        String(40), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    status_updated_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(FK_USER, ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class IncidentAlert(Base):
    """Alert yang dirujuk insiden. alert_id sengaja tanpa FK (soft reference)."""

    __tablename__ = "incident_alerts"
    __table_args__ = (Index("ix_incident_alerts_alert_id", "alert_id"),)

    incident_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    alert_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)


class ChatMessage(Base):
    """Satu pesan dalam thread (user_id, ref_id). ref_id = alert/insiden (soft reference, tanpa FK)."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_thread", "user_id", "ref_id", "id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(FK_USER, ondelete="SET NULL"), nullable=True
    )
    ref_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    author: Mapped[str] = mapped_column(String(10))  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(20), nullable=True)
    lang: Mapped[str] = mapped_column(String(8))
    provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cached: Mapped[bool] = mapped_column(Boolean, default=False)
    fallback: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    out_of_scope_ip: Mapped[bool] = mapped_column(Boolean, default=False)
    # Regenerate menandai pasangan lama (tidak dihapus): tidak tampil di riwayat default dan bukan konteks LLM.
    superseded: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=sa.false()
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class LlmAnswerCache(Base):
    """Cache jawaban LLM bersama semua akun. cache_key = sha256(versi prompt, intent, ref, lang, ...)."""

    __tablename__ = "llm_answer_cache"
    __table_args__ = (
        Index("ix_cache_expires", "expires_at"),
        Index("ix_cache_ref", "ref_id"),
    )

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    ref_id: Mapped[str] = mapped_column(String(40))
    intent: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    lang: Mapped[str] = mapped_column(String(8))
    prompt_version: Mapped[str] = mapped_column(String(24))
    text: Mapped[str] = mapped_column(Text)
    out_of_scope_ip: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("incident_id", "version", name="uq_reports_incident_version"),
        UniqueConstraint("file_name", name="uq_reports_file_name"),
        Index("ix_reports_created_at", "created_at"),
        Index("ix_reports_incident_id", "incident_id"),
    )

    report_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(40))  # soft reference
    alert_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    created_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(FK_USER, ondelete="SET NULL"), nullable=True
    )
    created_by_name: Mapped[str] = mapped_column(String(120))
    provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ai_generated: Mapped[bool] = mapped_column(Boolean)
    fallback_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    severity: Mapped[str] = mapped_column(String(16))
    predicted_class: Mapped[str] = mapped_column(String(40))
    language: Mapped[str] = mapped_column(String(8))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    file_name: Mapped[str] = mapped_column(String(80))


class LlmUsage(Base):
    __tablename__ = "llm_usage"

    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    model: Mapped[str] = mapped_column(String(80), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class LlmCooldown(Base):
    __tablename__ = "llm_cooldown"

    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    model: Mapped[str] = mapped_column(String(80), primary_key=True)
    until: Mapped[datetime] = mapped_column(UTCDateTime)
    reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=_now)


class Counter(Base):
    """Penghitung persisten (alert_seq, flow_seq, incident_seq, replay_cursor, ...)."""

    __tablename__ = "counters"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class TrafficBucket(Base):
    """Agregat traffic per menit (UTC) untuk grafik dashboard; baris > 24 jam dipangkas."""

    __tablename__ = "traffic_buckets"

    minute: Mapped[str] = mapped_column(String(20), primary_key=True)
    benign: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    malicious: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bytes_total: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    alerts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class TrafficClassBucket(Base):
    """Jumlah flow per (menit UTC, kelas prediksi) untuk SEMUA flow (termasuk Benign); dipangkas > 24 jam."""

    __tablename__ = "traffic_class_buckets"

    minute: Mapped[str] = mapped_column(String(20), primary_key=True)
    attack_class: Mapped[str] = mapped_column(String(40), primary_key=True)
    flows: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
