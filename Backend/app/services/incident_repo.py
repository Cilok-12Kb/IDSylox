"""Insiden di DB: tabel `incidents` + `incident_alerts` adalah sumber kebenaran (mode non-mock).

- Bentuk dict API TIDAK berubah (lihat `row_to_incident`). Insiden `ai_report` memuat report/reportData/reportMeta.
- ID dari counters (`incident_seq`), dialokasikan di transaksi BEGIN IMMEDIATE yang sama dengan insert: pembuatan
  bersamaan tidak menghasilkan ID kembar, dan satu alert tidak pernah mendapat dua insiden `ai_report`.
- `alerts.incident_id` diisi dalam transaksi yang sama dengan `incident_alerts` (hanya bila alert belum punya insiden).
- `seed_incident_seq()`: set_max(incident_seq) ke nomor INC tertinggi yang sudah dirujuk (reports, chat_messages,
  incidents) supaya insiden baru tidak memakai ulang nomor yang laporan lamanya masih ada (soft reference).
- Insiden tidak pernah dihapus retensi; alert-nya dilindungi lewat `incident_alerts` (services/retention.py).
- Tanpa kolom notes (ditunda).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Integer, cast, func, literal, select
from sqlalchemy.orm import Session

from app.db import counters
from app.db.models import Alert, ChatMessage, Incident, IncidentAlert, Report
from app.services.alert_repo import default_session, row_to_alert

logger = logging.getLogger("idsylox.incidents.repo")
Json = dict[str, Any]
SessionFactory = Callable[[], Session]
BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
INCIDENT_SEQ = "incident_seq"
INC_RE = re.compile(r"^INC-(\d+)$")
INC_PREFIX_LEN = len("INC-")
SEQ = cast(func.substr(Incident.id, INC_PREFIX_LEN + 1), Integer)


def incident_id(n: int) -> str:
    return f"INC-{n:04d}"


def _like(term: str) -> str:
    esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


def _title(a: Json) -> str:
    return f"[AI report] {a['attackClass']} from {a['srcIp']} against {a['dstIp']}"


def row_to_incident(r: Incident, alert_ids: list[str]) -> Json:
    out: Json = {
        "id": r.id,
        "title": r.title,
        "attackClass": r.attack_class,
        "severity": r.severity,
        "status": r.status,
        "srcIp": r.src_ip,
        "dstIp": r.dst_ip,
        "startedAt": r.started_at,
        "endedAt": r.ended_at,
        "alertIds": alert_ids,
        "alertCount": r.alert_count,
        "mitre": json.loads(r.mitre_json or "[]"),
        "summary": r.summary,
        "source": r.source,
    }
    if r.source == "ai_report":
        out["report"] = r.report or ""
        out["reportData"] = (
            json.loads(r.report_data_json) if r.report_data_json else None
        )
        out["reportMeta"] = json.loads(r.report_meta_json) if r.report_meta_json else {}
    if r.latest_report_id:
        out["latestReportId"] = r.latest_report_id
    return out


def highest_referenced_incident(s: Session) -> int:
    """Nomor INC tertinggi yang dirujuk reports, chat_messages, atau incidents (0 bila tidak ada)."""
    ids: set[str | None] = set(s.scalars(select(Report.incident_id).distinct()))
    ids |= set(
        s.scalars(
            select(ChatMessage.ref_id)
            .where(ChatMessage.ref_id.like("INC-%"))
            .distinct()
        )
    )
    ids |= set(s.scalars(select(Incident.id)))
    return max(
        (int(m.group(1)) for i in ids if i and (m := INC_RE.match(i))), default=0
    )


def seed_incident_seq(session_factory: SessionFactory | None = None) -> int:
    """set_max(incident_seq) ke nomor tertinggi yang sudah dirujuk. Idempoten; penghitung tidak pernah turun."""
    with (session_factory or default_session)() as s:
        s.connection(execution_options=BEGIN_IMMEDIATE)
        value = counters.set_max(s, INCIDENT_SEQ, highest_referenced_incident(s))
        s.commit()
    return value


class IncidentRepo:
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        self._sf = session_factory or default_session

    @property
    def session_factory(self) -> SessionFactory:
        return self._sf

    # ---- baca ---------------------------------------------------------------------------------------
    @staticmethod
    def _alert_ids(s: Session, ids: list[str]) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {i: [] for i in ids}
        if not ids:
            return out
        rows = s.execute(
            select(IncidentAlert.incident_id, IncidentAlert.alert_id)
            .where(IncidentAlert.incident_id.in_(ids))
            .order_by(IncidentAlert.incident_id, IncidentAlert.position)
        )
        for inc, alert in rows:
            out[inc].append(alert)
        return out

    def _many(self, s: Session, rows: list[Incident]) -> list[Json]:
        links = self._alert_ids(s, [r.id for r in rows])
        return [row_to_incident(r, links[r.id]) for r in rows]

    def list(
        self,
        status: str | None = None,
        severity: str | None = None,
        attack_class: str | None = None,
    ) -> list[Json]:
        stmt = select(Incident)
        if status:
            stmt = stmt.where(Incident.status == status)
        if severity:
            stmt = stmt.where(Incident.severity == severity)
        if attack_class:
            stmt = stmt.where(Incident.attack_class == attack_class)
        stmt = stmt.order_by(Incident.started_at.desc(), SEQ.desc())
        with self._sf() as s:
            return self._many(s, list(s.scalars(stmt)))

    def recent(self, limit: int) -> list[Json]:
        stmt = (
            select(Incident)
            .order_by(Incident.started_at.desc(), SEQ.desc())
            .limit(limit)
        )
        with self._sf() as s:
            return self._many(s, list(s.scalars(stmt)))

    def search(self, term: str, limit: int = 4) -> list[Json]:
        hay = func.lower(
            Incident.id
            + literal(" ")
            + Incident.title
            + literal(" ")
            + Incident.attack_class
        )
        stmt = (
            select(Incident)
            .where(hay.like(_like(term.lower()), escape="\\"))
            .order_by(Incident.started_at.desc(), SEQ.desc())
            .limit(limit)
        )
        with self._sf() as s:
            return self._many(s, list(s.scalars(stmt)))

    def get(self, incident_id_: str) -> Json | None:
        with self._sf() as s:
            row = s.get(Incident, incident_id_)
            return self._many(s, [row])[0] if row is not None else None

    def alerts_of(self, alert_ids: list[str]) -> list[Json]:
        if not alert_ids:
            return []
        with self._sf() as s:
            rows = {
                r.id: r for r in s.scalars(select(Alert).where(Alert.id.in_(alert_ids)))
            }
        return [row_to_alert(rows[a]) for a in alert_ids if a in rows]

    def find_ai_report_for_alert(self, alert_id: str) -> Json | None:
        stmt = (
            select(Incident)
            .join(IncidentAlert, IncidentAlert.incident_id == Incident.id)
            .where(IncidentAlert.alert_id == alert_id, Incident.source == "ai_report")
            .order_by(SEQ)
            .limit(1)
        )
        with self._sf() as s:
            row = s.scalar(stmt)
            return self._many(s, [row])[0] if row is not None else None

    def alert_ids_in_incidents(self, s: Session) -> set[str]:
        return {str(a) for a in s.scalars(select(IncidentAlert.alert_id).distinct())}

    # ---- tulis (semuanya satu transaksi BEGIN IMMEDIATE) ---------------------------------------------------
    def create_ai_report(
        self,
        alert: Json,
        parent_mitre: list[Json],
        report: str,
        report_data: Json | None,
        report_meta: Json,
        user_id: str | None,
    ) -> tuple[Json, bool]:
        """Buat insiden `ai_report` untuk satu alert -> (insiden, dibuat_baru).

        Idempoten per alert: bila sudah ada (mis. permintaan paralel menang lebih dulu) yang lama dikembalikan.
        ID dari counters di transaksi yang sama, jadi pembuatan bersamaan tidak menghasilkan ID kembar.
        """
        now = datetime.now(UTC)
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            dup = s.scalar(
                select(Incident)
                .join(IncidentAlert, IncidentAlert.incident_id == Incident.id)
                .where(
                    IncidentAlert.alert_id == alert["id"],
                    Incident.source == "ai_report",
                )
                .limit(1)
            )
            if dup is not None:
                out = self._many(s, [dup])[0]
                s.commit()
                return out, False
            iid = incident_id(counters.next_value(s, INCIDENT_SEQ))
            row = Incident(
                id=iid,
                title=_title(alert),
                summary=f"AI-generated report for {alert['id']}. Requires analyst review.",
                attack_class=alert["attackClass"],
                severity=alert["severity"],
                status="open",
                src_ip=alert["srcIp"],
                dst_ip=alert["dstIp"],
                started_at=alert["timestamp"],
                ended_at=alert["timestamp"],
                alert_count=1,
                mitre_json=json.dumps(parent_mitre),
                source="ai_report",
                report=report,
                report_data_json=json.dumps(report_data)
                if report_data is not None
                else None,
                report_meta_json=json.dumps(report_meta),
                created_by_user_id=user_id,
                updated_by_user_id=user_id,
                created_at=now,
                updated_at=now,
            )
            s.add(row)
            s.flush()
            s.add(IncidentAlert(incident_id=iid, alert_id=alert["id"], position=0))
            # alerts.incident_id konsisten dengan incident_alerts, transaksi yang sama (hanya bila masih kosong)
            s.execute(
                Alert.__table__.update()
                .where(Alert.id == alert["id"], Alert.incident_id.is_(None))
                .values(incident_id=iid)
            )
            s.flush()
            out = self._many(s, [row])[0]
            s.commit()
            return out, True

    def replace_report(
        self,
        incident_id_: str,
        alert: Json,
        report: str | None,
        report_data: Json | None,
        report_meta: Json,
        user_id: str | None,
    ) -> Json | None:
        """Ganti isi laporan template dengan hasil terbaru (id & status tetap)."""
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            row = s.get(Incident, incident_id_)
            if row is None:
                return None
            row.report = report or row.report
            row.report_data_json = (
                json.dumps(report_data) if report_data is not None else None
            )
            row.report_meta_json = json.dumps(report_meta)
            row.title = _title(alert)
            row.updated_by_user_id = user_id
            row.updated_at = datetime.now(UTC)
            s.flush()
            out = self._many(s, [row])[0]
            s.commit()
            return out

    def set_status(
        self, incident_id_: str, status: str, user_id: str | None
    ) -> Json | None:
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            row = s.get(Incident, incident_id_)
            if row is None:
                return None
            row.status = status
            row.updated_by_user_id = user_id
            row.updated_at = datetime.now(UTC)
            s.flush()
            out = self._many(s, [row])[0]
            s.commit()
            return out

    def add_alerts(
        self, incident_id_: str, alert_ids: list[str], user_id: str | None
    ) -> Json | None:
        """Tambah alert ke insiden: incident_alerts + alerts.incident_id + jumlah/rentang waktu, satu transaksi."""
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            row = s.get(Incident, incident_id_)
            if row is None:
                return None
            have = list(self._alert_ids(s, [incident_id_])[incident_id_])
            for aid in alert_ids:
                if aid in have:
                    continue
                s.add(
                    IncidentAlert(
                        incident_id=incident_id_, alert_id=aid, position=len(have)
                    )
                )
                s.execute(
                    Alert.__table__.update()
                    .where(Alert.id == aid, Alert.incident_id.is_(None))
                    .values(incident_id=incident_id_)
                )
                have.append(aid)
            s.flush()
            stamps = list(s.scalars(select(Alert.timestamp).where(Alert.id.in_(have))))
            row.alert_count = len(have)
            if stamps:
                row.started_at, row.ended_at = min(stamps), max(stamps)
            row.updated_by_user_id = user_id
            row.updated_at = datetime.now(UTC)
            s.flush()
            out = self._many(s, [row])[0]
            s.commit()
            return out

    def set_latest_report(
        self, incident_id_: str, report_id: str, meta: Json, markdown: str | None = None
    ) -> None:
        """Sinkronkan insiden setelah PDF dibuat (Incident Detail memakai report/reportMeta)."""
        with self._sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            row = s.get(Incident, incident_id_)
            if row is not None:
                row.latest_report_id = report_id
                row.report_meta_json = json.dumps(meta)
                if markdown is not None:
                    row.report = markdown
                s.commit()

    # ---- notifikasi -----------------------------------------------------------------------------------
    def notifications(self, limit: int = 5) -> list[Json]:
        """Sama dengan infra.notifications(): 5 insiden terbaru; 2 pertama belum dibaca."""
        return [
            {
                "id": f"ntf-{i + 1}",
                "title": f"{inc['id']}: {inc['attackClass']} from {inc['srcIp']}",
                "severity": inc["severity"],
                "timestamp": inc["startedAt"],
                "read": i > 1,
            }
            for i, inc in enumerate(self.recent(limit))
        ]
