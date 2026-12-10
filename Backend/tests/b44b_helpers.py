"""Helper test B4.4b: seed alert massal ke DB sementara, pembanding hitungan manual."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Engine, insert

from app.db.models import Alert, Flow
from tests.b44_helpers import T0, iso

CLASSES = ["DoS", "Exploits", "Fuzzers", "Generic", "Worms"]
SEVERITIES = ["low", "medium", "high", "critical"]
STATUSES = ["new", "investigating", "resolved", "false_positive"]


def seed_alerts(engine: Engine, n: int, *, base: datetime = T0) -> list[dict[str, Any]]:
    """n alert deterministik (bergilir kelas/severity/status). Mengembalikan daftar dict API (urut nomor)."""
    now = datetime.now(UTC)
    flows: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    for k in range(1, n + 1):
        ts = iso(base + timedelta(seconds=k))
        src = f"192.168.56.{110 + k % 10}"
        cls, sev, st = CLASSES[k % 5], SEVERITIES[k % 4], STATUSES[(k // 3) % 4]
        flows.append(
            {
                "id": f"flow-{100000 + k:05d}",
                "timestamp": ts,
                "src_ip": src,
                "dst_ip": "192.168.56.102",
                "src_port": 1000 + k,
                "dst_port": [80, 443, 22, 53][k % 4],
                "protocol": "TCP",
                "l7_proto": "L7/7",
                "in_bytes": 1,
                "out_bytes": 2,
                "in_pkts": 1,
                "out_pkts": 1,
                "duration_ms": 1,
                "predicted_class": cls,
                "confidence": round(0.5 + (k % 50) / 100, 2),
                "source": "replay",
                "ground_truth": "Benign",
                "raw_json": "{}",
                "probabilities_json": json.dumps([1.0]),
                "warnings_json": "[]",
                "model_sha256": "x",
                "created_at": now,
            }
        )
        a = {
            "id": f"alert-{k:04d}",
            "flow_id": f"flow-{100000 + k:05d}",
            "timestamp": ts,
            "src_ip": src,
            "dst_ip": "192.168.56.102",
            "src_port": 1000 + k,
            "dst_port": [80, 443, 22, 53][k % 4],
            "protocol": "TCP",
            "attack_class": cls,
            "severity": sev,
            "confidence": round(0.5 + (k % 50) / 100, 2),
            "status": st,
            "incident_id": None,
            "created_at": now,
            "updated_at": now,
        }
        alerts.append(a)
    with engine.begin() as c:
        for i in range(0, n, 500):
            c.execute(insert(Flow), flows[i : i + 500])
            c.execute(insert(Alert), alerts[i : i + 500])
    return alerts
