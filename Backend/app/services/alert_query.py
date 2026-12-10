"""GET /alerts dan statistik dashboard dieksekusi di SQL (bukan cache memori 5000).

Bentuk JSON hasil sama dengan sebelumnya. Perilaku filter dipertahankan:
- `ip` = substring pada srcIp ATAU dstIp; `search` = substring (huruf kecil) pada
  "id srcIp dstIp srcPort dstPort attackClass protocol".
- `sinceMs` = timestamp >= sekarang - sinceMs (string ISO UTC berurut sama dengan kronologis).
- sort severity memakai peringkat low<medium<high<critical (CASE); sort lain = kolom; tie-break = id.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Integer, case, cast, func, literal, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import ColumnElement, Select

from app.db.models import Alert
from app.services.alert_repo import ALERT_PREFIX_LEN, row_to_alert

Json = dict[str, Any]
SessionFactory = Callable[[], Session]
SORT_COLUMNS = {
    "timestamp": Alert.timestamp,
    "attackClass": Alert.attack_class,
    "confidence": Alert.confidence,
    "status": Alert.status,
}
SEVERITY_RANK = case(
    {"low": 0, "medium": 1, "high": 2, "critical": 3}, value=Alert.severity, else_=-1
)
SEARCH_TEXT = func.lower(
    Alert.id
    + literal(" ")
    + Alert.src_ip
    + literal(" ")
    + Alert.dst_ip
    + literal(" ")
    + cast(Alert.src_port, type_=Alert.id.type)
    + literal(" ")
    + cast(Alert.dst_port, type_=Alert.id.type)
    + literal(" ")
    + Alert.attack_class
    + literal(" ")
    + Alert.protocol
)


def _like(term: str) -> str:
    esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


def filters(
    *,
    ip: str | None,
    since_ms: int | None,
    severity: str | None,
    attack_class: str | None,
    status: str | None,
    search: str | None,
    now: datetime | None = None,
) -> list[ColumnElement[bool]]:
    where: list[ColumnElement[bool]] = []
    if severity:
        where.append(Alert.severity == severity)
    if attack_class:
        where.append(Alert.attack_class == attack_class)
    if status:
        where.append(Alert.status == status)
    if ip and ip.strip():
        pat = _like(ip.strip())
        where.append(
            or_(
                Alert.src_ip.like(pat, escape="\\"), Alert.dst_ip.like(pat, escape="\\")
            )
        )
    if since_ms:
        cutoff = (now or datetime.now(UTC)) - timedelta(milliseconds=since_ms)
        where.append(
            Alert.timestamp >= cutoff.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        )
    if search and search.strip():
        where.append(SEARCH_TEXT.like(_like(search.strip().lower()), escape="\\"))
    return where


def order_by(sort_by: str, sort_dir: str) -> list[ColumnElement[Any]]:
    primary = SEVERITY_RANK if sort_by == "severity" else SORT_COLUMNS[sort_by]
    seq = cast(func.substr(Alert.id, ALERT_PREFIX_LEN + 1), Integer)
    desc = sort_dir == "desc"
    return [
        primary.desc() if desc else primary.asc(),
        seq.desc() if desc else seq.asc(),
    ]


def list_query(
    where: list[ColumnElement[bool]], sort_by: str, sort_dir: str
) -> Select[Any]:
    return select(Alert).where(*where).order_by(*order_by(sort_by, sort_dir))


def page_alerts(
    sf: SessionFactory,
    *,
    page: int,
    size: int,
    sort_by: str = "timestamp",
    sort_dir: str = "desc",
    **flt: Any,
) -> Json:
    where = filters(**flt)
    with sf() as s:
        total = int(
            s.scalar(select(func.count()).select_from(Alert).where(*where)) or 0
        )
        stmt = (
            list_query(where, sort_by, sort_dir).offset((page - 1) * size).limit(size)
        )
        items = [row_to_alert(r) for r in s.scalars(stmt)]
    return {"items": items, "total": total, "page": page, "pageSize": size}


# ---- statistik dashboard (agregat di DB) -----------------------------------------------------------------
def count_by(sf: SessionFactory, column: Any) -> dict[str, int]:
    with sf() as s:
        return {
            str(k): int(n)
            for k, n in s.execute(select(column, func.count()).group_by(column))
        }


def alert_stats(sf: SessionFactory) -> Json:
    """Jumlah alert per kelas/severity/status + alert kritis aktif, semuanya dari DB."""
    with sf() as s:
        active_critical = int(
            s.scalar(
                select(func.count())
                .select_from(Alert)
                .where(Alert.severity == "critical", Alert.status != "false_positive")
            )
            or 0
        )
        top_ports = [
            {"port": int(p), "alerts": int(n)}
            for p, n in s.execute(
                select(Alert.dst_port, func.count().label("n"))
                .group_by(Alert.dst_port)
                .order_by(func.count().desc(), Alert.dst_port)
                .limit(5)
            )
        ]
        attackers = [
            {"ip": str(ip), "alerts": int(n)}
            for ip, n in s.execute(
                select(Alert.src_ip, func.count().label("n"))
                .group_by(Alert.src_ip)
                .order_by(func.count().desc(), Alert.src_ip)
                .limit(5)
            )
        ]
        recent = [
            row_to_alert(r)
            for r in s.scalars(
                select(Alert).order_by(*order_by("timestamp", "desc")).limit(10)
            )
        ]
    return {
        "byClass": count_by(sf, Alert.attack_class),
        "bySeverity": count_by(sf, Alert.severity),
        "byStatus": count_by(sf, Alert.status),
        "activeCritical": active_critical,
        "topPorts": top_ports,
        "topAttackers": attackers,
        "recent": recent,
    }


def top_class_for(sf: SessionFactory, ip: str) -> str:
    """Kelas serangan terbanyak dari satu IP sumber (seri -> nama kelas terkecil)."""
    with sf() as s:
        row = s.execute(
            select(Alert.attack_class)
            .where(Alert.src_ip == ip)
            .group_by(Alert.attack_class)
            .order_by(func.count().desc(), Alert.attack_class)
            .limit(1)
        ).first()
    return str(row[0]) if row else ""
