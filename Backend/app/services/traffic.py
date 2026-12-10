"""Agregat traffic per menit (UTC) di DB: upsert dari AlertWriter, baca untuk grafik dashboard, pangkas > 24 jam.

- Satu `TrafficEvent` per flow yang DIPROSES (termasuk Benign): menit (waktu pemrosesan), kelas prediksi, apakah
  berbahaya, byte (in+out), dan apakah memicu alert.
- Upsert aditif (`ON CONFLICT DO UPDATE ... = kolom + excluded`) dalam transaksi batch yang sama dengan alert.
- Bentuk keluaran `read_traffic` sama dengan grafik lama: {timestamp, benign, malicious, flowsPerSec, bytesPerSec, alerts}
  untuk 1440 menit terakhir (menit tanpa data = 0).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.models import TrafficBucket, TrafficClassBucket

Json = dict[str, Any]
WINDOW_MINUTES = 1440  # 24 jam


@dataclass(frozen=True)
class TrafficEvent:
    minute: str  # "YYYY-MM-DDTHH:MM:00Z"
    attack_class: str
    malicious: bool
    nbytes: int
    alert: bool


def minute_key(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:00Z")


def minute_of_iso(ts: str) -> str:
    """Menit dari timestamp API 'YYYY-MM-DDTHH:MM:SS.mmmZ' (format tetap)."""
    return ts[:16] + ":00Z"


def _parse_minute(key: str) -> datetime:
    return datetime.strptime(key, "%Y-%m-%dT%H:%M:00Z").replace(tzinfo=UTC)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def upsert(session: Session, events: Iterable[TrafficEvent]) -> None:
    """Tambahkan event ke bucket menit dan bucket per kelas (aditif, idempoten terhadap urutan)."""
    buckets: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    classes: dict[tuple[str, str], int] = defaultdict(int)
    for e in events:
        b = buckets[e.minute]
        b[1 if e.malicious else 0] += 1
        b[2] += e.nbytes
        b[3] += int(e.alert)
        classes[(e.minute, e.attack_class)] += 1
    if buckets:
        stmt = insert(TrafficBucket).values(
            [
                {
                    "minute": m,
                    "benign": v[0],
                    "malicious": v[1],
                    "bytes_total": v[2],
                    "alerts": v[3],
                }
                for m, v in buckets.items()
            ]
        )
        ex = stmt.excluded
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[TrafficBucket.minute],
                set_={
                    "benign": TrafficBucket.benign + ex.benign,
                    "malicious": TrafficBucket.malicious + ex.malicious,
                    "bytes_total": TrafficBucket.bytes_total + ex.bytes_total,
                    "alerts": TrafficBucket.alerts + ex.alerts,
                },
            )
        )
    if classes:
        cstmt = insert(TrafficClassBucket).values(
            [
                {"minute": m, "attack_class": c, "flows": n}
                for (m, c), n in classes.items()
            ]
        )
        session.execute(
            cstmt.on_conflict_do_update(
                index_elements=[
                    TrafficClassBucket.minute,
                    TrafficClassBucket.attack_class,
                ],
                set_={"flows": TrafficClassBucket.flows + cstmt.excluded.flows},
            )
        )


def window_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(second=0, microsecond=0) - timedelta(
        minutes=WINDOW_MINUTES - 1
    )


def prune(session: Session, now: datetime) -> int:
    """Hapus bucket di luar 24 jam terakhir. Mengembalikan jumlah baris bucket menit yang dihapus."""
    cutoff = minute_key(window_start(now))
    session.execute(
        delete(TrafficClassBucket).where(TrafficClassBucket.minute < cutoff)
    )
    res = session.execute(delete(TrafficBucket).where(TrafficBucket.minute < cutoff))
    return int(res.rowcount or 0)


def read_traffic(session: Session, now: datetime) -> list[Json]:
    start = window_start(now)
    rows = {
        r.minute: r
        for r in session.scalars(
            select(TrafficBucket).where(TrafficBucket.minute >= minute_key(start))
        )
    }
    out: list[Json] = []
    for i in range(WINDOW_MINUTES):
        m = start + timedelta(minutes=i)
        r = rows.get(minute_key(m))
        benign, mal = (r.benign, r.malicious) if r else (0, 0)
        out.append(
            {
                "timestamp": _iso(m),
                "benign": benign,
                "malicious": mal,
                "flowsPerSec": round((benign + mal) / 60, 2),
                "bytesPerSec": round((r.bytes_total if r else 0) / 60),
                "alerts": r.alerts if r else 0,
            }
        )
    return out


def read_class_counts(session: Session, now: datetime) -> dict[str, int]:
    """Jumlah flow per kelas prediksi dalam 24 jam terakhir (semua flow, termasuk Benign)."""
    cutoff = minute_key(window_start(now))
    out: dict[str, int] = {}
    for cls, n in session.execute(
        select(TrafficClassBucket.attack_class, TrafficClassBucket.flows).where(
            TrafficClassBucket.minute >= cutoff
        )
    ):
        out[cls] = out.get(cls, 0) + int(n)
    return out
