"""Tampilan turunan mock: dashboard dan topologi (port dari Frontend/src/mocks/)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from app.mocks import lab
from app.mocks.infra import OPEN
from app.mocks.lab import LAB
from app.mocks.store import iso

if TYPE_CHECKING:
    from app.mocks.store import MockStore

Json = dict[str, Any]


def _bucketize(vals: list[float], n: int = 12) -> list[float]:
    size = math.ceil(len(vals) / n)
    return [sum(vals[i * size : (i + 1) * size]) for i in range(n)]


def _change(spark: list[float]) -> float:
    h = len(spark) // 2
    prev, cur = sum(spark[:h]), sum(spark[h:])
    return 0 if prev == 0 else (cur - prev) / prev * 100


def _wobble(base: float, amp: float, n: int = 12) -> list[float]:
    return [base + math.sin(i * 1.7) * amp for i in range(n)]


def imbalance_hint(model: Json) -> str:
    """Petunjuk kelas tidak seimbang; porsi Benign dihitung dari support di artefak."""
    support = {m["attackClass"]: m["support"] for m in model["metrics"]}
    share = support.get("Benign", 0) / max(1, sum(support.values())) * 100
    return (
        f"Highly imbalanced dataset (Benign ~{share:.0f}%): high accuracy can mislead. "
        "Macro-F1 and MCC are more honest for rare attack classes."
    )


def _top_class(ip: str) -> str:
    """Kelas serangan paling sering dari `ip` (agregat DB)."""
    from app.db.session import get_session_factory
    from app.services.alert_query import top_class_for

    return top_class_for(get_session_factory(), ip)


def dashboard(s: MockStore, model: Json) -> Json:
    """KPI akurasi/latensi/macro-F1/MCC diambil dari artefak model (bukan angka karangan).

    Store replay yang dipersistenkan: grafik traffic, jumlah per kelas, alert kritis aktif, top attacker/port, dan
    alert terbaru dihitung di DB (agregat), bukan dari cache memori."""
    db = s.db_stats() if hasattr(s, "db_stats") else None
    accuracy_pct = model["overall"]["accuracy"] * 100
    latency_ms = model["latency"]["valueMs"]
    traffic = db["traffic"] if db else s.traffic
    flow_spark = _bucketize([p["benign"] + p["malicious"] for p in traffic])
    atk_spark = _bucketize([p["malicious"] for p in traffic])
    crit_spark = _bucketize([1 if p["malicious"] > 40 else 0 for p in traffic])
    active_crit_n = (
        db["activeCritical"]
        if db
        else sum(
            1
            for a in s.alerts
            if a["severity"] == "critical" and a["status"] != "false_positive"
        )
    )
    kpis = [
        {
            "key": "flows",
            "label": "Total Flows (24h)",
            "value": sum(flow_spark),
            "decimals": 0,
            "changePct": _change(flow_spark),
            "higherIsWorse": False,
            "spark": flow_spark,
        },
        {
            "key": "attacks",
            "label": "Attacks Detected",
            "value": sum(atk_spark),
            "decimals": 0,
            "changePct": _change(atk_spark),
            "higherIsWorse": True,
            "spark": atk_spark,
        },
        {
            "key": "critical",
            "label": "Active Critical Alerts",
            "value": active_crit_n,
            "decimals": 0,
            "changePct": _change(crit_spark),
            "higherIsWorse": True,
            "spark": crit_spark,
        },
        {
            "key": "accuracy",
            "label": "Model Accuracy",
            "value": round(accuracy_pct, 1),
            "unit": "%",
            "decimals": 1,
            "changePct": 0,
            "higherIsWorse": False,
            "spark": _wobble(accuracy_pct, 0.1),
            "hint": imbalance_hint(model),
            "secondary": [
                {
                    "label": "Macro-F1",
                    "value": round(model["overall"]["macroF1"] * 100, 1),
                    "unit": "%",
                    "decimals": 1,
                },
                {
                    "label": "MCC",
                    "value": round(model["extra"]["headline"]["mcc"], 3),
                    "decimals": 3,
                },
            ],
        },
        {
            "key": "latency",
            "label": "Avg Inference Latency",
            "value": latency_ms,
            "unit": "ms",
            "decimals": 1,
            "changePct": 0,
            "higherIsWorse": True,
            "spark": _wobble(latency_ms, 0.5),
        },
    ]
    dist: dict[str, int] = dict(db["flowsByClass"]) if db else {}
    if not db:
        for f in s.flows:
            dist[f["predictedClass"]] = dist.get(f["predictedClass"], 0) + 1
    by_src: dict[str, dict[str, int]] = {}
    by_port: dict[int, int] = {}
    for a in () if db else s.alerts:
        m = by_src.setdefault(a["srcIp"], {})
        m[a["attackClass"]] = m.get(a["attackClass"], 0) + 1
        by_port[a["dstPort"]] = by_port.get(a["dstPort"], 0) + 1
    attackers = sorted(
        (
            {
                "ip": ip,
                "alerts": sum(m.values()),
                "topClass": max(m.items(), key=lambda e: e[1])[0],
            }
            for ip, m in by_src.items()
        ),
        key=lambda x: -x["alerts"],
    )[:5]
    ports = sorted(
        (
            {"port": p, "service": lab.L7.get(p, "Unknown"), "alerts": c}
            for p, c in by_port.items()
        ),
        key=lambda x: -x["alerts"],
    )[:5]
    if db:
        attackers = [{**a, "topClass": _top_class(a["ip"])} for a in db["topAttackers"]]
        ports = [
            {
                "port": p["port"],
                "service": lab.L7.get(p["port"], "Unknown"),
                "alerts": p["alerts"],
            }
            for p in db["topPorts"]
        ]
    return {
        "kpis": kpis,
        "traffic": traffic,
        "classDistribution": [
            {"attackClass": c, "count": dist.get(c, 0)} for c in s.class_names
        ],
        "recentAlerts": db["recent"] if db else s.alerts[:10],
        "topAttackers": attackers,
        "topPorts": ports,
    }


def topology(s: MockStore) -> Json:
    host = {h["ip"]: h for h in s.hosts}

    def as_src(ip: str) -> list[Json]:
        return [a for a in s.alerts if a["srcIp"] == ip]

    def as_dst(ip: str) -> list[Json]:
        return [a for a in s.alerts if a["dstIp"] == ip]

    def mk(
        nid: str,
        kind: str,
        label: str,
        ip: str,
        os_: str,
        related: list[Json],
        attacking: bool,
    ) -> Json:
        h = host.get(ip)
        return {
            "id": nid,
            "kind": kind,
            "label": label,
            "ip": ip,
            "os": os_,
            "status": h["status"] if h else "online",
            "attacking": attacking,
            "flowsPerSec": h["flowsPerSec"] if h else 0,
            "flowCount": sum(1 for f in s.flows if ip in (f["srcIp"], f["dstIp"])),
            "alertCount": len(related),
            "recentAlerts": sorted(related, key=lambda a: a["timestamp"], reverse=True)[
                :5
            ],
        }

    atk = any(a["status"] in OPEN for a in as_src(LAB["kali"]))
    nodes = [
        mk(
            "kali",
            "attacker",
            "Kali Linux",
            LAB["kali"],
            "Kali Linux 2024.4 (attacker VM)",
            as_src(LAB["kali"]),
            atk,
        ),
        mk(
            "router",
            "router",
            "Gateway",
            "192.168.56.100",
            "Virtual router / host-only network",
            [],
            False,
        ),
        mk(
            "ubuntu",
            "server",
            "Ubuntu Server",
            LAB["ubuntu"],
            "Ubuntu Server 22.04 (target VM)",
            as_dst(LAB["ubuntu"]),
            False,
        ),
        mk(
            "windows",
            "ids",
            "Windows 11 · IDSylox",
            LAB["windows"],
            "Windows 11 Pro (IDS host)",
            [],
            False,
        ),
    ]
    nodes[1]["flowCount"] = len(s.flows)
    nodes[1]["flowsPerSec"] = nodes[0]["flowsPerSec"] + nodes[2]["flowsPerSec"]
    nodes[2]["status"] = "under_attack" if atk else "online"

    def link(lid: str, a: str, b: str, attacking: bool, fps: float, cnt: int) -> Json:
        return {
            "id": lid,
            "from": a,
            "to": b,
            "attacking": attacking,
            "flowsPerSec": fps,
            "alertCount": cnt,
        }

    return {
        "nodes": nodes,
        "links": [
            link(
                "kali-router",
                "kali",
                "router",
                atk,
                nodes[0]["flowsPerSec"],
                len(as_src(LAB["kali"])),
            ),
            link(
                "router-ubuntu",
                "router",
                "ubuntu",
                atk,
                nodes[2]["flowsPerSec"],
                len(as_dst(LAB["ubuntu"])),
            ),
            link("router-windows", "router", "windows", False, 12.4, 0),
        ],
        "updatedAt": iso(datetime.now(UTC)),
    }
