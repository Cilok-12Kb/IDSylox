"""Store in-memori untuk mode replay: flow & alert dari pipeline ASLI (ring buffer, DB di B4).

Subclass MockStore hanya agar kompatibel dengan router/view yang sudah ada (flows, alerts, incidents,
traffic, hosts, settings, lock). Tidak ada data mock di sini.
"""

from __future__ import annotations

import hashlib
import logging
import random
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

from app.ml.artifacts import PipelineArtifacts
from app.ml.pipeline import FlowPrediction
from app.mocks.infra import build_hosts
from app.mocks.lab import LAB
from app.mocks.store import MockStore, iso
from app.services.replay_source import ReplayData
from app.services.severity import NO_ALERT, severity_for

logger = logging.getLogger("idsylox.replay")
Json = dict[str, Any]
RING_SIZE = 5000
SOURCE_LABEL = "Replay (NF-UNSW-NB15-v3 test)"
PROTOCOLS = {1: "ICMP", 6: "TCP", 17: "UDP"}


@dataclass
class FlowExtra:
    """Data detail per flow yang tidak ikut di daftar /flows."""

    raw: dict[str, str]
    features: np.ndarray  # float32 (736,)
    probabilities: list[float]
    warnings: list[str]
    ground_truth: str


def num(value: str, is_int: bool) -> float | int | str:
    """Nilai CSV -> angka untuk tampilan. inf/nan dikembalikan sebagai teks."""
    text = value.strip().lower()
    if text in {"inf", "-inf", "+inf", "nan", ""}:
        return text or "nan"
    f = float(text)
    return int(f) if is_int else f


REPLAY_POOL_START = 110
REPLAY_POOL_SIZE = 10  # 192.168.56.110-119


def display_ips(raw: dict[str, str]) -> tuple[str, str]:
    """IP lab TAMPILAN (bukan dari CSV). Deterministik dari test_row_index (atau isi fitur mentah).

    Sengaja TIDAK menerima label/prediksi: ground truth tidak boleh bocor lewat IP ke UI maupun LLM.
    Sumber: pool klien simulasi 192.168.56.110-119 (menurut hash baris), tujuan selalu Ubuntu Server.
    Host IDSylox (.1) dan Kali (.101) tidak dipakai sebagai sumber replay.
    """
    key = raw.get("test_row_index") or "|".join(
        f"{k}={raw[k]}" for k in sorted(raw) if k != "Attack_Label"
    )
    digest = hashlib.sha256(f"idsylox-display-ip:{key}".encode()).digest()
    return f"192.168.56.{REPLAY_POOL_START + digest[0] % REPLAY_POOL_SIZE}", LAB[
        "ubuntu"
    ]


class ReplayStore(MockStore):
    """Menggantikan MockStore saat LIVE_SOURCE=replay."""

    def __init__(
        self, art: PipelineArtifacts, info: ReplayData, seed: int = 42
    ) -> None:
        self.art = art
        self.info = info
        self.class_names = list(art.class_names)
        self.rng = random.Random(seed)
        self.lock = threading.RLock()
        self.now = datetime.now(UTC)
        self.flows: list[Json] = []
        self.alerts: list[Json] = []
        self.incidents: list[Json] = []  # korelasi insiden = fase berikutnya
        self.extras: dict[str, FlowExtra] = {}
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
        self.alert_seq = 0
        minute = self.now.replace(second=0, microsecond=0)
        self.traffic: list[Json] = [
            self._bucket(minute - timedelta(minutes=1439 - i)) for i in range(1440)
        ]
        self._bytes = 0.0

    @property
    def hosts(self) -> list[Json]:  # type: ignore[override]
        return build_hosts(self)

    @staticmethod
    def _bucket(ts: datetime) -> Json:
        return {
            "timestamp": iso(ts),
            "benign": 0,
            "malicious": 0,
            "flowsPerSec": 0.0,
            "bytesPerSec": 0,
            "alerts": 0,
        }

    def _count_traffic(
        self, ts: datetime, malicious: bool, nbytes: float, alert: bool
    ) -> None:
        minute = ts.replace(second=0, microsecond=0)
        last = datetime.fromisoformat(self.traffic[-1]["timestamp"])
        while last < minute:
            last += timedelta(minutes=1)
            self.traffic.append(self._bucket(last))
            self.traffic.pop(0)
            self._bytes = 0.0
        b = self.traffic[-1]
        b["malicious" if malicious else "benign"] += 1
        self._bytes += nbytes
        b["flowsPerSec"] = round((b["benign"] + b["malicious"]) / 60, 2)
        b["bytesPerSec"] = round(self._bytes / 60)
        b["alerts"] += int(alert)

    @staticmethod
    def _ips(raw: dict[str, str]) -> tuple[str, str]:
        return display_ips(raw)

    def ingest(
        self,
        raw: dict[str, str],
        ground_truth: str,
        pred: FlowPrediction,
        ts: datetime | None = None,
    ) -> tuple[Json, Json | None]:
        """Simpan satu flow hasil prediksi; buat alert bila prediksi non-Benign."""
        ts = ts or datetime.now(UTC)

        def i(col: str) -> int:
            v = num(raw[col], True)
            return int(v) if isinstance(v, (int, float)) else 0

        src, dst = self._ips(raw)
        with self.lock:
            self._flow_seq += 1
            fid = f"flow-{self._flow_seq:05d}"
            l7 = num(raw["L7_PROTO"], False)
            flow: Json = {
                "id": fid,
                "timestamp": iso(ts),
                "srcIp": src,
                "dstIp": dst,
                "srcPort": i("L4_SRC_PORT"),
                "dstPort": i("L4_DST_PORT"),
                "protocol": PROTOCOLS.get(i("PROTOCOL"), "OTHER"),
                "l7Proto": f"L7/{l7:g}" if isinstance(l7, (int, float)) else "L7/?",
                "inBytes": i("IN_BYTES"),
                "outBytes": i("OUT_BYTES"),
                "inPkts": i("IN_PKTS"),
                "outPkts": i("OUT_PKTS"),
                "durationMs": i("FLOW_DURATION_MILLISECONDS"),
                "label": ground_truth,
                "groundTruth": ground_truth,
                "source": "replay",
                "predictedClass": pred.predicted_class,
                "confidence": pred.confidence,
            }
            self.flows.insert(0, flow)
            self.extras[fid] = FlowExtra(
                raw, pred.features, pred.probabilities, pred.warnings, ground_truth
            )
            alert = self._maybe_alert(flow)
            self._count_traffic(
                ts,
                pred.predicted_class != "Benign",
                flow["inBytes"] + flow["outBytes"],
                alert is not None,
            )
            while len(self.flows) > RING_SIZE:
                old = self.flows.pop()
                self.extras.pop(old["id"], None)
                self.alerts = [a for a in self.alerts if a["flowId"] != old["id"]]
            return flow, alert

    def _maybe_alert(self, flow: Json) -> Json | None:
        severity = severity_for(flow["predictedClass"], flow["confidence"])
        if severity == NO_ALERT:
            return None
        self.alert_seq += 1
        alert: Json = {
            "id": f"alert-{self.alert_seq:04d}",
            "flowId": flow["id"],
            "timestamp": flow["timestamp"],
            "srcIp": flow["srcIp"],
            "dstIp": flow["dstIp"],
            "srcPort": flow["srcPort"],
            "dstPort": flow["dstPort"],
            "protocol": flow["protocol"],
            "attackClass": flow["predictedClass"],
            "severity": severity,
            "confidence": flow["confidence"],
            "status": "new",
            "incidentId": None,
        }
        self.alerts.insert(0, alert)
        return alert

    def emit_live(
        self,
    ) -> tuple[Json, Json | None]:  # pragma: no cover - ReplayFeeder yang mengisi
        raise RuntimeError("ReplayStore diisi oleh ReplayFeeder, bukan emit_live()")
