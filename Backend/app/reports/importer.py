"""Impor sekali jalan `index.json` lama ke tabel `reports` (idempoten).

- `INSERT ... ON CONFLICT DO NOTHING`: baris yang sudah ada (report_id, (incident_id, version), atau file_name)
  tidak digandakan dan tidak ditimpa.
- Entri tidak valid dilewati dengan log WARNING (alasan saja, tanpa isi entri).
- File PDF TIDAK dipindah/diubah. PDF yang tidak ada tetap diimpor (GET /pdf kemudian 404, seperti sebelumnya).
- Setelah seluruh entri diproses, `index.json` diganti nama menjadi `index.json.imported` (tidak dihapus),
  sehingga impor berikutnya tidak melakukan apa pun. JSON rusak/tidak terbaca: file dibiarkan apa adanya.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.models import Report
from app.reports.store import FILE_NAME, REPORT_ID

logger = logging.getLogger("idsylox.reports.import")
Json = dict[str, Any]
IMPORTED_SUFFIX = ".imported"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
LANGS = {"id", "en"}


@dataclass
class ImportResult:
    imported: int = 0
    skipped_existing: int = 0
    skipped_invalid: int = 0
    missing_pdf: int = 0
    renamed_to: str | None = None
    found: bool = False


def _parse_time(value: object) -> datetime:
    if not isinstance(value, str):
        raise TypeError("createdAt")
    dt = datetime.fromisoformat(value)  # menerima akhiran "Z" (Python >= 3.11)
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _opt_str(entry: Json, key: str, limit: int) -> str | None:
    value = entry.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(key)
    return value


def _req_str(entry: Json, key: str, limit: int) -> str:
    value = _opt_str(entry, key, limit)
    if not value:
        raise ValueError(key)
    return value


def _check_core(entry: Json) -> tuple[str, str, int, int, str, str, bool]:
    report_id, file_name = entry.get("reportId"), entry.get("file")
    if not isinstance(report_id, str) or not REPORT_ID.match(report_id):
        raise ValueError("reportId")
    if not isinstance(file_name, str) or not FILE_NAME.match(file_name):
        raise ValueError("file")
    version, size = entry.get("version"), entry.get("sizeBytes")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise ValueError("version")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise ValueError("sizeBytes")
    sha, language = entry.get("sha256"), entry.get("language")
    ai = entry.get("aiGenerated")
    if not isinstance(sha, str) or not SHA256.match(sha):
        raise ValueError("sha256")
    if language not in LANGS:
        raise ValueError("language")
    if not isinstance(ai, bool):
        raise TypeError("aiGenerated")
    return report_id, file_name, version, size, sha, language, ai


def to_row(entry: object) -> Report:
    """Validasi satu entri index.json -> Report. ValueError/TypeError bila tidak valid."""
    if not isinstance(entry, dict):
        raise TypeError("entri bukan objek")
    report_id, file_name, version, size, sha, language, ai = _check_core(entry)
    return Report(
        report_id=report_id,
        incident_id=_req_str(entry, "incidentId", 40),
        alert_id=_opt_str(entry, "alertId", 40),
        version=version,
        created_at=_parse_time(entry.get("createdAt")),
        created_by_user_id=None,  # nama tidak dapat dipetakan pasti ke user
        created_by_name=_opt_str(entry, "createdBy", 120) or "",
        provider=_opt_str(entry, "provider", 20),
        model=_opt_str(entry, "model", 80),
        ai_generated=ai,
        fallback_reason=_opt_str(entry, "fallbackReason", 40),
        severity=_req_str(entry, "severity", 16),
        predicted_class=_req_str(entry, "predictedClass", 40),
        language=language,
        sha256=sha,
        size_bytes=size,
        file_name=file_name,
    )


def _row_values(row: Report) -> Json:
    return {c.name: getattr(row, c.name) for c in Report.__table__.columns}


def _mark_imported(index: Path) -> Path:
    dest = index.with_name(index.name + IMPORTED_SUFFIX)
    if dest.exists():  # jangan menimpa arsip impor sebelumnya
        stamp = f"{datetime.now(UTC):%Y%m%d%H%M%S}"
        dest = index.with_name(f"{index.name}{IMPORTED_SUFFIX}.{stamp}")
    os.replace(index, dest)
    return dest


def import_reports_index(
    session_factory: Callable[[], Session], reports_dir: Path
) -> ImportResult:
    result = ImportResult()
    index = reports_dir / "index.json"
    if not index.is_file():
        return result
    result.found = True
    try:
        data = json.loads(index.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("index.json tidak terbaca/rusak: impor dilewati, file dibiarkan")
        return result
    if not isinstance(data, list):
        logger.warning("index.json bukan daftar: impor dilewati, file dibiarkan")
        return result

    with session_factory() as s:
        s.connection(execution_options={"sqlite_begin": "IMMEDIATE"})
        for pos, entry in enumerate(data):
            try:
                row = to_row(entry)
            except (ValueError, TypeError) as exc:
                result.skipped_invalid += 1
                logger.warning(
                    "index.json entri #%d dilewati (tidak valid: %s)", pos, exc
                )
                continue
            stmt = insert(Report).values(**_row_values(row)).on_conflict_do_nothing()
            if s.execute(stmt).rowcount:
                result.imported += 1
                if not (reports_dir / row.file_name).is_file():
                    result.missing_pdf += 1
                    logger.warning(
                        "laporan %s diimpor tetapi file PDF tidak ada", row.report_id
                    )
            else:
                result.skipped_existing += 1
        s.commit()
    result.renamed_to = _mark_imported(index).name
    logger.info(
        "impor index.json: imported=%d sudah_ada=%d tidak_valid=%d pdf_hilang=%d -> %s",
        result.imported,
        result.skipped_existing,
        result.skipped_invalid,
        result.missing_pdf,
        result.renamed_to,
    )
    return result
