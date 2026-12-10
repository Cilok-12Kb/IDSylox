"""Data mock in-memory (port dari Frontend/src/mocks/). Hanya untuk B1; diganti inferensi live di B2."""

from __future__ import annotations

import random
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

from app.mocks import lab
from app.mocks.lab import LAB

Json = dict[str, Any]
OPEN = {"new", "investigating"}
ATTACK_ONLY = list(lab.ATTACK_WEIGHTS.keys())


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def secs(ts: str) -> float:
    return datetime.fromisoformat(ts).timestamp()


class MockStore:
    def __init__(self, class_names: list[str], seed: int = 20260126) -> None:
        from app.mocks.infra import build_hosts, build_traffic

        self.class_names = class_names
        self.rng = random.Random(seed)
        self.lock = threading.RLock()
        self.now = datetime.now(UTC)
        self.flows: list[Json] = []
        self.alerts: list[Json] = []
        self.incidents: list[Json] = []
        self.settings: Json = {
            "monitoredInterface": "vboxnet0",
            "confidenceThreshold": 0.7,
            "notifications": {
                "critical": True,
                "high": True,
                "push": False,
                "emailDigest": False,
            },
            "theme": "dark",
        }
        self._flow_seq = 100_000
        self._build_flows(600)
        self._build_alerts(60)
        self._build_incidents()
        self.traffic = build_traffic(self)
        self.hosts = build_hosts(self)
        self.alert_seq = len(self.alerts)

    # Titik baca tunggal (ReplayStore menimpa dengan fallback DB): jangan memindai .alerts/.flows langsung.
    def find_alert(self, alert_id: str) -> Json | None:
        return next((a for a in self.alerts if a["id"] == alert_id), None)

    def find_flow(self, flow_id: str) -> Json | None:
        return next((f for f in self.flows if f["id"] == flow_id), None)

    def extra_for(self, flow_id: str) -> Any:
        return None  # data detail per flow hanya ada di ReplayStore

    def rand(self, a: float, b: float) -> float:
        return a + self.rng.random() * (b - a)

    def randint(self, a: int, b: int) -> int:
        return self.rng.randint(a, b)

    def weighted(self, items: list[Any], weights: list[float]) -> Any:
        return self.rng.choices(items, weights=weights, k=1)[0]

    def build_flow(self, i: int, attack: bool, ts: datetime) -> Json:
        r = self.rng
        label = (
            self.weighted(ATTACK_ONLY, [lab.ATTACK_WEIGHTS[c] for c in ATTACK_ONLY])
            if attack
            else "Benign"
        )
        if label == "Benign":
            src = r.choice([LAB["windows"], LAB["workstation"], LAB["ubuntu"]])
            dst = (
                r.choice([LAB["windows"], LAB["workstation"]])
                if src == LAB["ubuntu"]
                else LAB["ubuntu"]
            )
            dport = r.choice([80, 443, 22, 53, 3306])
            proto = "UDP" if dport == 53 else "TCP"
        else:
            src = LAB["kali"]
            dst = (
                r.choice([LAB["ubuntu"], LAB["workstation"]])
                if label == "Worms"
                else LAB["ubuntu"]
            )
            dport = r.choice(lab.ATTACK_PORTS[label])
            proto = "UDP" if label == "DoS" and dport == 53 else "TCP"
        dos = label == "DoS"
        in_pkts = self.randint(1, 4) if dos else self.randint(2, 180)
        out_pkts = 0 if dos else self.randint(1, 160)
        correct = r.random() < 0.94
        return {
            "id": f"flow-{i:05d}",
            "timestamp": iso(ts),
            "srcIp": src,
            "dstIp": dst,
            "srcPort": self.randint(32768, 60999),
            "dstPort": dport,
            "protocol": proto,
            "l7Proto": lab.L7.get(dport, "Unknown"),
            "inBytes": in_pkts * self.randint(40, 1400),
            "outBytes": out_pkts * self.randint(40, 1400),
            "inPkts": in_pkts,
            "outPkts": out_pkts,
            "durationMs": self.randint(0, 40) if dos else self.randint(5, 30000),
            "label": label,
            "predictedClass": label if correct else r.choice(self.class_names),
            "confidence": self.rand(0.82, 0.999) if correct else self.rand(0.5, 0.8),
        }

    def _build_flows(self, count: int) -> None:
        span = 24 * 3600.0
        out = []
        for i in range(count):
            off = -span + (i / count) * span + self.rand(0, span / count)
            out.append(
                self.build_flow(
                    i, self.rng.random() < 0.3, self.now + timedelta(seconds=off)
                )
            )
        self.flows = sorted(out, key=lambda f: f["timestamp"], reverse=True)

    @staticmethod
    def alert_from_flow(alert_id: str, f: Json, status: str) -> Json:
        cls = f["predictedClass"]
        return {
            "id": alert_id,
            "flowId": f["id"],
            "timestamp": f["timestamp"],
            "srcIp": f["srcIp"],
            "dstIp": f["dstIp"],
            "srcPort": f["srcPort"],
            "dstPort": f["dstPort"],
            "protocol": f["protocol"],
            "attackClass": cls,
            "severity": lab.SEVERITY_BY_CLASS[cls],
            "confidence": f["confidence"],
            "status": status,
            "incidentId": None,
        }

    def _build_alerts(self, count: int) -> None:
        malicious = [f for f in self.flows if f["predictedClass"] != "Benign"][:count]
        statuses = ["new", "investigating", "resolved", "false_positive"]
        self.alerts = [
            self.alert_from_flow(
                f"alert-{i + 1:04d}", f, self.weighted(statuses, [45, 25, 20, 10])
            )
            for i, f in enumerate(malicious)
        ]

    def _build_incidents(self) -> None:
        window = 15 * 60
        ordered = sorted(self.alerts, key=lambda a: a["timestamp"])
        groups: list[list[Json]] = []
        for a in ordered:
            for g in groups:
                last = g[-1]
                if (
                    last["attackClass"] == a["attackClass"]
                    and last["srcIp"] == a["srcIp"]
                    and last["dstIp"] == a["dstIp"]
                    and secs(a["timestamp"]) - secs(last["timestamp"]) <= window
                ):
                    g.append(a)
                    break
            else:
                groups.append([a])
        statuses = ["open", "investigating", "mitigated", "closed"]
        incs: list[Json] = []
        for i, g in enumerate(groups):
            first = g[0]
            iid = f"INC-{i + 1:04d}"
            for a in g:
                a["incidentId"] = iid
            incs.append(
                {
                    "id": iid,
                    "title": f"{first['attackClass']} activity from {first['srcIp']} against {first['dstIp']}",
                    "attackClass": first["attackClass"],
                    "severity": first["severity"],
                    "status": self.weighted(statuses, [35, 30, 20, 15]),
                    "srcIp": first["srcIp"],
                    "dstIp": first["dstIp"],
                    "startedAt": first["timestamp"],
                    "endedAt": g[-1]["timestamp"],
                    "alertIds": [a["id"] for a in g],
                    "alertCount": len(g),
                    "mitre": lab.MITRE[first["attackClass"]],
                    "summary": f"{len(g)} correlated alert(s) classified as {first['attackClass']} targeting {first['dstIp']}.",
                }
            )
        self.incidents = sorted(incs, key=lambda i: i["startedAt"], reverse=True)

    def emit_live(self) -> tuple[Json, Json | None]:
        """Satu flow baru (~35% berbahaya) dan alert bila berbahaya."""
        with self.lock:
            self._flow_seq += 1
            flow = self.build_flow(
                self._flow_seq, self.rng.random() < 0.35, datetime.now(UTC)
            )
            flow["predictedClass"] = flow["label"]
            self.flows.insert(0, flow)
            self.traffic[-1][
                "benign" if flow["label"] == "Benign" else "malicious"
            ] += 1
            if flow["predictedClass"] == "Benign":
                return flow, None
            self.alert_seq += 1
            alert = self.alert_from_flow(f"alert-{self.alert_seq:04d}", flow, "new")
            self.alerts.insert(0, alert)
            return flow, alert
