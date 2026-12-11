"""Traffic, host, dashboard, topology, notifikasi mock (port dari Frontend/src/mocks/)."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from app.mocks.lab import LAB

if TYPE_CHECKING:
    from app.mocks.store import MockStore

Json = dict[str, Any]
OPEN = {"new", "investigating"}


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_traffic(s: MockStore) -> list[Json]:
    bursts = [180, 520, 910, 1260]
    pts: list[Json] = []
    for m in range(1440):
        daily = 40 + 25 * math.sin((m / 1440) * math.pi * 2 - 1.2)
        burst = sum(90 * math.exp(-(((m - c) / 18) ** 2)) for c in bursts)
        fps = max(2.0, daily + burst + s.rand(-6, 6))
        extra = s.rand(5, 40) if s.rng.random() < 0.2 else s.rand(0, 6)
        pts.append(
            {
                "timestamp": _iso(s.now - timedelta(minutes=1439 - m)),
                "benign": round(fps * 60 * 0.9) - round(burst * 60 * 0.7),
                "malicious": round(burst * 60 * 0.7 + extra),
                "flowsPerSec": round(fps * 10) / 10,
                "bytesPerSec": round(fps * s.rand(700, 1100)),
                "alerts": s.randint(2, 9)
                if burst > 20
                else (1 if s.rng.random() < 0.05 else 0),
            }
        )
    return pts


def build_hosts(s: MockStore) -> list[Json]:
    def ago(sec: float) -> str:
        return _iso(s.now - timedelta(seconds=sec))

    base = [
        (
            "host-kali",
            "kali-attacker",
            LAB["kali"],
            "attacker",
            "Kali Linux 2024.4",
            "online",
            41.2,
            ago(2),
        ),
        (
            "host-ubuntu",
            "ubuntu-server",
            LAB["ubuntu"],
            "server",
            "Ubuntu Server 22.04",
            "under_attack",
            58.7,
            ago(1),
        ),
        (
            "host-windows",
            "win11-host",
            LAB["windows"],
            "host",
            "Windows 11 Pro",
            "online",
            12.4,
            ago(1.5),
        ),
        (
            "host-sensor",
            "idsylox-sensor",
            LAB["sensor"],
            "sensor",
            "Ubuntu Server 22.04",
            "online",
            0,
            ago(0.5),
        ),
        (
            "host-ws",
            "win11-workstation",
            LAB["workstation"],
            "host",
            "Windows 11 Pro",
            "offline",
            0,
            ago(3 * 3600),
        ),
    ]
    return [
        {
            "id": i,
            "hostname": h,
            "ip": ip,
            "role": role,
            "os": os_,
            "status": st,
            "flowsPerSec": fps,
            "alerts24h": sum(1 for a in s.alerts if ip in (a["dstIp"], a["srcIp"])),
            "lastSeen": seen,
        }
        for i, h, ip, role, os_, st, fps, seen in base
    ]


def notifications(s: MockStore) -> list[Json]:
    repo = getattr(s, "incident_repo", None)
    if repo is not None:  # insiden dipersistenkan: baca dari DB
        return repo.notifications()  # type: ignore[no-any-return]
    return [
        {
            "id": f"ntf-{i + 1}",
            "title": f"{inc['id']}: {inc['attackClass']} from {inc['srcIp']}",
            "severity": inc["severity"],
            "timestamp": inc["startedAt"],
            "read": i > 1,
        }
        for i, inc in enumerate(s.incidents[:5])
    ]


def sensor() -> Json:
    return {
        "state": "live",
        "name": "sensor-lab-01",
        "lastFlowAt": _iso(datetime.now(UTC)),
    }
