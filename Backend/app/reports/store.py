"""Penyimpanan PDF laporan + index.json (sementara; dipindah ke DB di B4).

Keamanan: nama file dibuat SERVER saja (<INCIDENT_ID>_v<N>_<yyyymmddHHMMSS>.pdf), tidak pernah dari input user;
reportId divalidasi dengan regex ketat; path hasil resolve harus berada di dalam folder laporan (anti path traversal).
Penulisan PDF dan index atomik (file sementara + os.replace). Satu lock per proses menjaga nomor versi.
"""

from __future__ import annotations

import hashlib
import json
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
Builder = Callable[[int, datetime], tuple[bytes, Json]]


def safe_incident_id(incident_id: str) -> str:
    return SAFE_INCIDENT.sub("", incident_id)[:32] or "INC"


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


class ReportStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.RLock()

    @property
    def index_path(self) -> Path:
        return self.root / "index.json"

    def _load(self) -> list[Json]:
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return (
            [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []
        )

    def _save(self, items: list[Json]) -> None:
        _atomic_write(
            self.index_path,
            json.dumps(items, ensure_ascii=False, indent=1).encode("utf-8"),
        )

    @staticmethod
    def public(item: Json) -> Json:
        return {k: item.get(k) for k in PUBLIC_FIELDS}

    def create(self, incident_id: str, build: Builder) -> Json:
        """Alokasikan versi berikutnya, render lewat `build(version, created_at)`, simpan PDF + index. Atomik per proses."""
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            items = self._load()
            version = 1 + max(
                (
                    int(i["version"])
                    for i in items
                    if i.get("incidentId") == incident_id
                ),
                default=0,
            )
            now = datetime.now(UTC)
            pdf, fields = build(version, now)
            name = f"{safe_incident_id(incident_id)}_v{version}_{now:%Y%m%d%H%M%S}.pdf"
            if not FILE_NAME.match(name):
                raise ValueError("nama file laporan tidak valid")
            _atomic_write(self.root / name, pdf)
            item: Json = {
                **fields,
                "reportId": f"rpt-{secrets.token_hex(6)}",
                "incidentId": incident_id,
                "version": version,
                "createdAt": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "sha256": hashlib.sha256(pdf).hexdigest(),
                "sizeBytes": len(pdf),
                "file": name,
            }
            items.append(item)
            self._save(items)
            return self.public(item)

    def get(self, report_id: str) -> Json | None:
        if not REPORT_ID.match(report_id):
            return None
        return next((i for i in self._load() if i.get("reportId") == report_id), None)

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
        term = search.strip().lower()
        out = []
        for i in sorted(
            self._load(), key=lambda x: str(x.get("createdAt", "")), reverse=True
        ):
            hay = f"{i.get('reportId')} {i.get('incidentId')} {i.get('alertId')} {i.get('predictedClass')}".lower()
            if (
                (not term or term in hay)
                and (not severity or i.get("severity") == severity)
                and (not cls or i.get("predictedClass") == cls)
                and (ai is None or bool(i.get("aiGenerated")) == ai)
                and (not incident_id or i.get("incidentId") == incident_id)
            ):
                out.append(self.public(i))
        return out

    def delete(self, report_id: str) -> bool:
        with self._lock:
            items = self._load()
            item = next((i for i in items if i.get("reportId") == report_id), None)
            if item is None or not REPORT_ID.match(report_id):
                return False
            path = self.pdf_path(item)
            self._save([i for i in items if i is not item])
            if path is not None:
                path.unlink(missing_ok=True)
            return True

    def clear(self) -> None:
        """Hanya untuk test."""
        with self._lock:
            for p in self.root.glob("*.pdf"):
                p.unlink(missing_ok=True)
            self.index_path.unlink(missing_ok=True)


@lru_cache
def get_report_store(root: str) -> ReportStore:
    return ReportStore(Path(root))
