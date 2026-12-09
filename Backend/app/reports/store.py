"""Penyimpanan laporan: metadata di tabel `reports` (sumber kebenaran), PDF di folder laporan.

Keamanan: nama file dibuat SERVER saja (<INCIDENT_ID>_v<N>_<yyyymmddHHMMSS>.pdf), tidak pernah dari input user;
reportId divalidasi dengan regex ketat; path hasil resolve harus berada di dalam folder laporan (anti traversal).

Versi v<N> per insiden dihitung dari DB. Baris di-INSERT di transaksi BEGIN IMMEDIATE (cek versi masih bebas)
dan dilindungi UNIQUE(incident_id, version): bila bentrok versi dihitung ulang dan PDF dirender ulang.
PDF ditulis SETELAH baris tersimpan, jadi pihak yang kalah tidak pernah menimpa file pemenang.
Referensi incident_id/alert_id sengaja soft (tanpa FK): laporan adalah snapshot.
`index.json` tidak lagi ditulis (lihat reports/importer.py).
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import tempfile
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Report
from app.db.session import get_session_factory

logger = logging.getLogger("idsylox.reports")
Json = dict[str, Any]
REPORT_ID = re.compile(r"^rpt-[0-9a-f]{12}$")
SAFE_INCIDENT = re.compile(r"[^A-Za-z0-9-]")
FILE_NAME = re.compile(r"^[A-Za-z0-9-]{1,32}_v\d{1,5}_\d{14}\.pdf$")
PUBLIC_FIELDS = (
    "reportId",
    "incidentId",
    "alertId",
    "version",
    "createdAt",
    "createdBy",
    "provider",
    "model",
    "aiGenerated",
    "fallbackReason",
    "severity",
    "predictedClass",
    "sha256",
    "sizeBytes",
    "language",
)
MAX_ATTEMPTS = 5
Builder = Callable[[int, datetime], tuple[bytes, Json]]
SessionFactory = Callable[[], Session]


def safe_incident_id(incident_id: str) -> str:
    return SAFE_INCIDENT.sub("", incident_id)[:32] or "INC"


def iso_seconds(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def to_item(row: Report) -> Json:
    """Baris DB -> dict yang sama dengan entri index.json lama (PUBLIC_FIELDS + `file`)."""
    return {
        "alertId": row.alert_id,
        "createdBy": row.created_by_name,
        "provider": row.provider,
        "model": row.model,
        "aiGenerated": row.ai_generated,
        "fallbackReason": row.fallback_reason,
        "severity": row.severity,
        "predictedClass": row.predicted_class,
        "language": row.language,
        "reportId": row.report_id,
        "incidentId": row.incident_id,
        "version": row.version,
        "createdAt": iso_seconds(row.created_at),
        "sha256": row.sha256,
        "sizeBytes": row.size_bytes,
        "file": row.file_name,
    }


class ReportStore:
    def __init__(
        self, root: Path, session_factory: SessionFactory | None = None
    ) -> None:
        self.root = root
        self._sf = session_factory
        self._lock = threading.RLock()  # menyerialkan pembuatan di satu proses

    def _session(self) -> Session:
        return (self._sf or get_session_factory())()

    @staticmethod
    def public(item: Json) -> Json:
        return {k: item.get(k) for k in PUBLIC_FIELDS}

    def _next_version(self, incident_id: str) -> int:
        with self._session() as s:
            top = s.scalar(
                select(func.max(Report.version)).where(
                    Report.incident_id == incident_id
                )
            )
        return 1 + int(top or 0)

    @staticmethod
    def _version_taken(s: Session, incident_id: str, version: int) -> bool:
        return (
            s.scalar(
                select(Report.report_id).where(
                    Report.incident_id == incident_id, Report.version == version
                )
            )
            is not None
        )

    def _insert(self, row: Report) -> bool:
        """True bila tersimpan; False bila versi sudah diambil pihak lain (pemanggil mencoba ulang)."""
        with self._session() as s:
            s.connection(execution_options={"sqlite_begin": "IMMEDIATE"})
            if self._version_taken(s, row.incident_id, row.version):
                return False
            s.add(row)
            try:
                s.commit()
            except IntegrityError:
                s.rollback()
                if self._version_taken(s, row.incident_id, row.version):
                    return False
                raise  # bukan bentrok versi: jangan ditelan
            return True

    def _new_row(
        self,
        incident_id: str,
        version: int,
        now: datetime,
        pdf: bytes,
        fields: Json,
        user_id: str | None,
    ) -> Report:
        name = f"{safe_incident_id(incident_id)}_v{version}_{now:%Y%m%d%H%M%S}.pdf"
        if not FILE_NAME.match(name):
            raise ValueError("nama file laporan tidak valid")
        return Report(
            report_id=f"rpt-{secrets.token_hex(6)}",
            incident_id=incident_id,
            alert_id=fields.get("alertId"),
            version=version,
            created_at=now,
            created_by_user_id=user_id,
            created_by_name=str(fields.get("createdBy") or ""),
            provider=fields.get("provider"),
            model=fields.get("model"),
            ai_generated=bool(fields.get("aiGenerated")),
            fallback_reason=fields.get("fallbackReason"),
            severity=str(fields["severity"]),
            predicted_class=str(fields["predictedClass"]),
            language=str(fields["language"]),
            sha256=hashlib.sha256(pdf).hexdigest(),
            size_bytes=len(pdf),
            file_name=name,
        )

    def create(
        self, incident_id: str, build: Builder, user_id: str | None = None
    ) -> Json:
        """Alokasikan versi berikutnya, render lewat `build(version, created_at)`, simpan baris lalu PDF."""
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            row: Report | None = None
            pdf = b""
            for attempt in range(1, MAX_ATTEMPTS + 1):
                version = self._next_version(incident_id)
                now = datetime.now(UTC)
                pdf, fields = build(version, now)
                row = self._new_row(incident_id, version, now, pdf, fields, user_id)
                item = to_item(row)
                if self._insert(row):
                    break
                logger.warning(
                    "versi laporan bentrok incident=%s v%d, mencoba ulang (%d/%d)",
                    incident_id,
                    version,
                    attempt,
                    MAX_ATTEMPTS,
                )
            else:
                raise RuntimeError("gagal mengalokasikan versi laporan")
            try:
                _atomic_write(self.root / row.file_name, pdf)
            except BaseException:
                self._delete_row(row.report_id)  # jangan tinggalkan baris tanpa file
                raise
            return self.public(item)

    def _delete_row(self, report_id: str) -> None:
        with self._session() as s:
            s.execute(delete(Report).where(Report.report_id == report_id))
            s.commit()

    def get(self, report_id: str) -> Json | None:
        if not REPORT_ID.match(report_id):
            return None
        with self._session() as s:
            row = s.get(Report, report_id)
            return to_item(row) if row is not None else None

    def pdf_path(self, item: Json) -> Path | None:
        """Path PDF yang aman (di dalam folder laporan), atau None."""
        name = str(item.get("file", ""))
        if not FILE_NAME.match(name):
            return None
        path = (self.root / name).resolve()
        return path if path.parent == self.root.resolve() and path.is_file() else None

    def list(
        self,
        *,
        search: str = "",
        severity: str = "",
        cls: str = "",
        ai: bool | None = None,
        incident_id: str = "",
    ) -> list[Json]:
        stmt = select(Report).order_by(Report.created_at.desc(), Report.version.desc())
        if severity:
            stmt = stmt.where(Report.severity == severity)
        if cls:
            stmt = stmt.where(Report.predicted_class == cls)
        if ai is not None:
            stmt = stmt.where(Report.ai_generated == ai)
        if incident_id:
            stmt = stmt.where(Report.incident_id == incident_id)
        term = search.strip().lower()
        with self._session() as s:
            items = [to_item(r) for r in s.scalars(stmt)]
        return [
            self.public(i)
            for i in items
            if not term
            or term
            in f"{i['reportId']} {i['incidentId']} {i['alertId']} {i['predictedClass']}".lower()
        ]

    def delete(self, report_id: str) -> bool:
        """Hapus baris DB lalu file PDF. File yang sudah hilang tidak membuat gagal."""
        if not REPORT_ID.match(report_id):
            return False
        with self._lock:
            item = self.get(report_id)
            if item is None:
                return False
            path = self.pdf_path(item)
            self._delete_row(report_id)
            if path is not None:
                path.unlink(missing_ok=True)
            return True

    def clear(self) -> None:
        """Hanya untuk test."""
        with self._lock:
            with self._session() as s:
                s.execute(delete(Report))
                s.commit()
            for p in self.root.glob("*.pdf"):
                p.unlink(missing_ok=True)


@lru_cache
def get_report_store(root: str) -> ReportStore:
    return ReportStore(Path(root))
