"""Retensi alert yang dipersistenkan + penentuan alert terlindungi.

`protected_alert_ids()` adalah SATU-SATUNYA tempat yang menentukan alert mana yang tidak boleh dihapus pruning.
Sumbernya: tabel `reports` (kolom alert_id) + tabel `incident_alerts` (insiden dipersistenkan di B4.5).
Insiden itu sendiri tidak pernah dihapus retensi.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Integer, cast, delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Alert, ChatMessage, Flow, IncidentAlert, Report
from app.db.session import get_session_factory

logger = logging.getLogger("idsylox.alerts.retention")
BEGIN_IMMEDIATE = {"sqlite_begin": "IMMEDIATE"}
PRUNE_BATCH = 500
IN_CHUNK = 500  # batas variabel SQLite per statement
SessionFactory = Callable[[], Session]
Clock = Callable[[], datetime]


def incident_alert_ids(
    session: Session, extra: Iterable[dict[str, Any]] | None = None
) -> set[str]:
    """Alert yang dirujuk insiden: tabel `incident_alerts` (+ `extra` = insiden memori mode mock, bila ada)."""
    out = {str(a) for a in session.scalars(select(IncidentAlert.alert_id).distinct())}
    for inc in extra or ():
        out.update(str(a) for a in inc.get("alertIds", ()))
    return out


def protected_alert_ids(
    session: Session, incidents: Iterable[dict[str, Any]] | None = None
) -> set[str]:
    """Alert yang TIDAK boleh dipangkas: dirujuk laporan (reports.alert_id) atau insiden."""
    ids = {str(a) for a in session.scalars(select(Report.alert_id).distinct()) if a}
    return ids | incident_alert_ids(session, incidents)


def _chunks(items: list[str]) -> Iterable[list[str]]:
    for i in range(0, len(items), IN_CHUNK):
        yield items[i : i + IN_CHUNK]


def prune_alerts(
    session_factory: SessionFactory | None = None,
    *,
    retention_days: int,
    max_rows: int,
    incidents: Iterable[dict[str, Any]] | None = None,
    now: datetime | None = None,
) -> list[str]:
    """Hapus alert yang lewat umur/jumlah dan tidak terlindungi, per batch (satu transaksi pendek per batch).

    Ikut terhapus: flow pemicunya (FK CASCADE) dan chat_messages yang merujuk alert itu (soft ref, eksplisit).
    Mengembalikan ID yang dihapus (agar cache memori disinkronkan).
    """
    if retention_days <= 0 and max_rows <= 0:
        return []
    sf = session_factory or (lambda: get_session_factory()())
    now = now or datetime.now(UTC)
    deleted: list[str] = []
    while True:
        with sf() as s:
            s.connection(execution_options=BEGIN_IMMEDIATE)
            protected = protected_alert_ids(s, incidents)
            victims = _select_victims(s, retention_days, max_rows, protected, now)
            if not victims:
                s.commit()
                break
            for chunk in _chunks(victims):
                s.execute(delete(ChatMessage).where(ChatMessage.ref_id.in_(chunk)))
                s.execute(delete(Alert).where(Alert.id.in_(chunk)))
            s.execute(  # flow yatim (tidak dirujuk alert mana pun)
                delete(Flow).where(Flow.id.not_in(select(Alert.flow_id)))
            )
            s.commit()
            deleted.extend(victims)
        if len(victims) < PRUNE_BATCH:
            break
    if deleted:
        logger.warning("retensi: %d alert dipangkas", len(deleted))
    return deleted


def _select_victims(
    s: Session,
    retention_days: int,
    max_rows: int,
    protected: set[str],
    now: datetime,
) -> list[str]:
    seq = cast(func.substr(Alert.id, len("alert-") + 1), Integer)
    victims: list[str] = []
    if retention_days > 0:
        cutoff = (now - timedelta(days=retention_days)).strftime("%Y-%m-%dT%H:%M:%S")
        old = (
            select(Alert.id)
            .where(Alert.timestamp < cutoff)
            .order_by(Alert.timestamp, seq)
            .limit(PRUNE_BATCH + len(protected))
        )
        victims = [a for a in s.scalars(old) if a not in protected][:PRUNE_BATCH]
    if max_rows > 0 and len(victims) < PRUNE_BATCH:
        total = int(s.scalar(select(func.count()).select_from(Alert)) or 0)
        excess = (
            total - len(victims) - max_rows
        )  # kelebihan setelah yang sudah dipilih (umur)
        if excess > 0:
            chosen = set(victims)
            oldest = (
                select(Alert.id)
                .order_by(Alert.timestamp, seq)
                .limit(excess + len(protected) + len(chosen))
            )
            for a in s.scalars(oldest):
                if a in protected or a in chosen:
                    continue  # terlindungi: dilewati, ambil yang berikutnya
                victims.append(a)
                chosen.add(a)
                excess -= 1
                if excess <= 0 or len(victims) >= PRUNE_BATCH:
                    break
    return victims
