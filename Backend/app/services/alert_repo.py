"""Akses DB alert/flow replay: konversi baris <-> dict API dan data detail dari raw_json.

- `flows` hanya untuk flow yang memicu alert. Tanpa BLOB fitur: fitur/gambar dihitung ulang dari `raw_json`
  (kolom mentah NetFlow). Kolom `Attack_Label` DIBUANG dari raw_json: ground truth hanya ada di kolom `ground_truth`.
- `model_sha256` = SHA-256 berkas model dari manifest.json saat alert dibuat.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.db import counters
from app.db.models import Alert, Counter, Flow
from app.db.session import get_session_factory

logger = logging.getLogger("idsylox.alerts.repo")
Json = dict[str, Any]
SessionFactory = Callable[[], Session]
GROUND_TRUTH_KEY = "Attack_Label"
ALERT_PREFIX_LEN = len("alert-")  # substr SQL 1-based: mulai di +1
FLOW_PREFIX_LEN = len("flow-")


def default_session() -> Session:
    return get_session_factory()()


def active_model_sha256() -> str | None:
    """SHA-256 berkas model aktif menurut manifest.json (None bila tidak terbaca)."""
    from app.ml import artifacts as art

    try:
        name = art.model_config()["model_file"]
        return str(art.manifest()["files"][name]["sha256"])
    except (KeyError, art.ArtifactError, OSError):
        return None


def seq_of(identifier: str, prefix_len: int) -> int:
    try:
        return int(identifier[prefix_len:])
    except ValueError:
        return 0


@dataclass
class AlertRecord:
    """Satu alert + flow pemicunya, siap ditulis (kolom DB). Dibuat di event loop, ditulis di thread penulis."""

    flow: Json | None
    alert: Json | None
    alert_n: int
    flow_n: int
    traffic: Any = None  # TrafficEvent: SEMUA flow yang diproses (termasuk Benign)
    cursor: int | None = None  # indeks absolut baris CSV berikutnya setelah record ini


@dataclass
class StoredFlow:
    raw: dict[str, str]
    probabilities: list[float]
    warnings: list[str]
    ground_truth: str | None
    model_sha256: str | None


def build_record(
    flow: Json,
    alert: Json,
    raw: Mapping[str, str],
    probabilities: list[float],
    warnings: list[str],
    model_sha: str | None,
    traffic: Any = None,
    cursor: int | None = None,
) -> AlertRecord:
    now = datetime.now(UTC)
    clean_raw = {k: v for k, v in raw.items() if k != GROUND_TRUTH_KEY}
    flow_row: Json = {
        "id": flow["id"],
        "timestamp": flow["timestamp"],
        "src_ip": flow["srcIp"],
        "dst_ip": flow["dstIp"],
        "src_port": flow["srcPort"],
        "dst_port": flow["dstPort"],
        "protocol": flow["protocol"],
        "l7_proto": flow["l7Proto"],
        "in_bytes": flow["inBytes"],
        "out_bytes": flow["outBytes"],
        "in_pkts": flow["inPkts"],
        "out_pkts": flow["outPkts"],
        "duration_ms": flow["durationMs"],
        "predicted_class": flow["predictedClass"],
        "confidence": flow["confidence"],
        "source": flow.get("source", "replay"),
        "ground_truth": flow.get("groundTruth"),
        "raw_json": json.dumps(clean_raw, ensure_ascii=False),
        "probabilities_json": json.dumps(probabilities),
        "warnings_json": json.dumps(warnings),
        "model_sha256": model_sha,
        "created_at": now,
    }
    alert_row: Json = {
        "id": alert["id"],
        "flow_id": alert["flowId"],
        "timestamp": alert["timestamp"],
        "src_ip": alert["srcIp"],
        "dst_ip": alert["dstIp"],
        "src_port": alert["srcPort"],
        "dst_port": alert["dstPort"],
        "protocol": alert["protocol"],
        "attack_class": alert["attackClass"],
        "severity": alert["severity"],
        "confidence": alert["confidence"],
        "status": alert["status"],
        "incident_id": alert.get("incidentId"),
        "created_at": now,
        "updated_at": now,
    }
    return AlertRecord(
        flow_row,
        alert_row,
        seq_of(alert["id"], ALERT_PREFIX_LEN),
        seq_of(flow["id"], FLOW_PREFIX_LEN),
        traffic,
        cursor,
    )


def traffic_only(traffic: Any, cursor: int | None) -> AlertRecord:
    """Flow yang diproses tetapi tidak memicu alert (mis. Benign): hanya agregat traffic + posisi."""
    return AlertRecord(None, None, 0, 0, traffic, cursor)


def row_to_alert(r: Alert) -> Json:
    return {
        "id": r.id,
        "flowId": r.flow_id,
        "timestamp": r.timestamp,
        "srcIp": r.src_ip,
        "dstIp": r.dst_ip,
        "srcPort": r.src_port,
        "dstPort": r.dst_port,
        "protocol": r.protocol,
        "attackClass": r.attack_class,
        "severity": r.severity,
        "confidence": r.confidence,
        "status": r.status,
        "incidentId": r.incident_id,
    }


def row_to_flow(r: Flow) -> Json:
    return {
        "id": r.id,
        "timestamp": r.timestamp,
        "srcIp": r.src_ip,
        "dstIp": r.dst_ip,
        "srcPort": r.src_port,
        "dstPort": r.dst_port,
        "protocol": r.protocol,
        "l7Proto": r.l7_proto,
        "inBytes": r.in_bytes,
        "outBytes": r.out_bytes,
        "inPkts": r.in_pkts,
        "outPkts": r.out_pkts,
        "durationMs": r.duration_ms,
        "label": r.ground_truth,
        "groundTruth": r.ground_truth,
        "source": r.source,
        "predictedClass": r.predicted_class,
        "confidence": r.confidence,
    }


class AlertRepo:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._sf = session_factory or default_session

    @property
    def session_factory(self) -> SessionFactory:
        return self._sf

    def get_alert(self, alert_id: str) -> Json | None:
        with self._sf() as s:
            row = s.get(Alert, alert_id)
            return row_to_alert(row) if row is not None else None

    def get_flow(self, flow_id: str) -> Json | None:
        with self._sf() as s:
            row = s.get(Flow, flow_id)
            return row_to_flow(row) if row is not None else None

    def load_recent(self, limit: int) -> list[Json]:
        """Alert terbaru dulu (urut nomor urut ID, bukan teks)."""
        seq = cast(func.substr(Alert.id, ALERT_PREFIX_LEN + 1), Integer)
        stmt = select(Alert).order_by(seq.desc()).limit(limit)
        with self._sf() as s:
            return [row_to_alert(r) for r in s.scalars(stmt)]

    def load_stored_flow(self, flow_id: str) -> StoredFlow | None:
        with self._sf() as s:
            row = s.get(Flow, flow_id)
            if row is None:
                return None
            return StoredFlow(
                raw=json.loads(row.raw_json),
                probabilities=[float(v) for v in json.loads(row.probabilities_json)],
                warnings=[str(w) for w in json.loads(row.warnings_json)],
                ground_truth=row.ground_truth,
                model_sha256=row.model_sha256,
            )

    def read_resume(self, cursor_name: str, fp_name: str) -> tuple[int, int | None]:
        """(posisi tersimpan, fingerprint tersimpan atau None bila belum pernah)."""
        with self._sf() as s:
            fp = s.scalar(select(Counter.value).where(Counter.name == fp_name))
            return counters.get_counter(s, cursor_name), (
                None if fp is None else int(fp)
            )

    def write_resume(
        self, cursor_name: str, cursor: int, fp_name: str, fp: int
    ) -> None:
        with self._sf() as s:
            s.connection(execution_options={"sqlite_begin": "IMMEDIATE"})
            counters.set_value(s, cursor_name, cursor)
            counters.set_value(s, fp_name, fp)
            s.commit()

    def related(self, src_ip: str, exclude_flow: str, limit: int = 12) -> list[Json]:
        """Flow lain dari sumber yang sama (terbaru dulu) untuk panel 'related'."""
        stmt = (
            select(Flow)
            .where(Flow.src_ip == src_ip, Flow.id != exclude_flow)
            .order_by(Flow.timestamp.desc())
            .limit(limit)
        )
        with self._sf() as s:
            return [row_to_flow(r) for r in s.scalars(stmt)]

    def seqs(self) -> tuple[int, int]:
        """(alert_seq, flow_seq) terakhir = max(counters, nomor tertinggi di tabel). ID baru = +1: tidak bentrok."""
        a_n = cast(func.substr(Alert.id, ALERT_PREFIX_LEN + 1), Integer)
        f_n = cast(func.substr(Flow.id, FLOW_PREFIX_LEN + 1), Integer)
        with self._sf() as s:
            a = max(
                counters.get_counter(s, "alert_seq"),
                int(s.scalar(select(func.max(a_n))) or 0),
            )
            f = max(
                counters.get_counter(s, "flow_seq"),
                int(s.scalar(select(func.max(f_n))) or 0),
            )
        return a, f
