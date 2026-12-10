"""Helper test B4.4a: DB sementara, record alert palsu, jam disuntik."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.orm import sessionmaker

from app.services.alert_repo import AlertRecord, build_record

T0 = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
Json = dict[str, Any]


def sf_of(engine: Engine) -> Any:
    return sessionmaker(bind=engine, expire_on_commit=False)


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def make_record(
    n: int,
    *,
    ts: datetime = T0,
    cls: str = "DoS",
    status: str = "new",
    src: str = "192.168.56.110",
    truth: str | None = "Benign",
    sha: str | None = "sha-A",
) -> AlertRecord:
    flow: Json = {
        "id": f"flow-{100000 + n:05d}",
        "timestamp": iso(ts),
        "srcIp": src,
        "dstIp": "192.168.56.102",
        "srcPort": 4000 + n,
        "dstPort": 80,
        "protocol": "TCP",
        "l7Proto": "L7/7",
        "inBytes": 10,
        "outBytes": 20,
        "inPkts": 1,
        "outPkts": 2,
        "durationMs": 5,
        "label": truth,
        "groundTruth": truth,
        "source": "replay",
        "predictedClass": cls,
        "confidence": 0.9,
    }
    alert: Json = {
        "id": f"alert-{n:04d}",
        "flowId": flow["id"],
        "timestamp": flow["timestamp"],
        "srcIp": src,
        "dstIp": "192.168.56.102",
        "srcPort": flow["srcPort"],
        "dstPort": 80,
        "protocol": "TCP",
        "attackClass": cls,
        "severity": "high",
        "confidence": 0.9,
        "status": status,
        "incidentId": None,
    }
    raw = {"L4_SRC_PORT": str(4000 + n), "Attack_Label": "SHOULD-NOT-BE-STORED"}
    return build_record(flow, alert, raw, [0.1, 0.9], [], sha)


def count(engine: Engine, table: str) -> int:
    with engine.connect() as c:
        return int(c.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)


def ids(engine: Engine, table: str = "alerts") -> list[str]:
    with engine.connect() as c:
        q = text(f"SELECT id FROM {table} ORDER BY id")
        return [r[0] for r in c.execute(q)]


class Tick:
    """Jam monotonic palsu."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t

    def advance(self, s: float) -> None:
        self.t += s


_ = timedelta
