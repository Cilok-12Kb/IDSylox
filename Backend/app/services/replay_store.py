"""Store untuk mode replay: flow & alert dari pipeline ASLI. Memori = cache cepat untuk UI/WS; DB = sumber kebenaran.

Alert (dan flow pemicunya) ditulis ke DB lewat AlertWriter (batch, thread tersendiri). Ring buffer TIDAK lagi
menghapus alert: flow lama keluar dari ring, alert-nya tetap ada di DB dan dibaca lewat find_alert/find_flow.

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
from app.services.alert_repo import (
    AlertRepo,
    active_model_sha256,
    build_record,
    traffic_only,
)
from app.services.incident_repo import IncidentRepo
from app.services.replay_source import ReplayData
from app.services.severity import NO_ALERT, severity_for
from app.services.traffic import TrafficEvent, minute_key

logger = logging.getLogger("idsylox.replay")
Json = dict[str, Any]
RING_SIZE = 5000
MEMORY_ALERTS = 5000  # alert terbaru yang di-cache di memori (sisanya ada di DB)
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
    model_sha256: str | None = None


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
        self,
        art: PipelineArtifacts,
        info: ReplayData,
        seed: int = 42,
        repo: AlertRepo | None = None,
    ) -> None:
        self.art = art
        self.info = info
        self.class_names = list(art.class_names)
        self.rng = random.Random(seed)
        self.lock = threading.RLock()
        self.now = datetime.now(UTC)
        self.flows: list[Json] = []
        self.alerts: list[Json] = []
        self.incidents: list[
            Json
        ] = []  # tidak dipakai: insiden ada di DB (incident_repo)
        self.incident_repo = IncidentRepo(repo.session_factory) if repo else None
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
        self.repo = repo
        self.writer: Any = (
            None  # AlertWriter (diset lifespan); None = tanpa persistensi (unit test)
        )
        self.model_sha256 = active_model_sha256()
        # ID dilanjutkan dari DB (max counters/tabel); flow dasar 100000 seperti sebelumnya.
        a, f = repo.seqs() if repo else (0, 0)
        self._flow_seq = max(100_000, f)
        self.alert_seq = a
        self._pending: list[Any] = []  # AlertRecord menunggu `await drain()`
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
        cursor: int | None = None,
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
                raw,
                pred.features,
                pred.probabilities,
                pred.warnings,
                ground_truth,
                self.model_sha256,
            )
            alert = self._maybe_alert(flow)
            self._count_traffic(
                ts,
                pred.predicted_class != "Benign",
                flow["inBytes"] + flow["outBytes"],
                alert is not None,
            )
            if self.writer is not None:
                event = TrafficEvent(
                    minute_key(ts),
                    pred.predicted_class,
                    pred.predicted_class != "Benign",
                    flow["inBytes"] + flow["outBytes"],
                    alert is not None,
                )
                if alert is not None:
                    self._pending.append(
                        build_record(
                            flow,
                            alert,
                            raw,
                            [float(v) for v in pred.probabilities],
                            list(pred.warnings),
                            self.model_sha256,
                            event,
                            cursor,
                        )
                    )
                else:  # Benign: tidak ada baris flow/alert, hanya agregat traffic + posisi
                    self._pending.append(traffic_only(event, cursor))
            while (
                len(self.flows) > RING_SIZE
            ):  # ring = cache memori; alert TIDAK dihapus (ada di DB)
                old = self.flows.pop()
                self.extras.pop(old["id"], None)
            del self.alerts[MEMORY_ALERTS:]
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

    # ---- persistensi ------------------------------------------------------------------------------
    async def drain(self) -> None:
        """Serahkan record yang menunggu ke AlertWriter. `await put` = backpressure bila antrean penuh."""
        if self.writer is None:
            return
        pending, self._pending = self._pending, []
        for rec in pending:
            await self.writer.put(rec)

    def hydrate(self, limit: int) -> int:
        """Muat alert terbaru dari DB ke cache memori (flow pemicunya ikut). Dipanggil sebelum prefill."""
        if self.repo is None:
            return 0
        loaded = self.repo.load_recent(limit)
        with self.lock:
            known = {a["id"] for a in self.alerts}
            for a in loaded:
                if a["id"] in known:
                    continue
                self.alerts.append(a)  # terbaru dulu, sama dengan insert(0) saat live
        return len(loaded)

    def forget_alerts(self, ids: list[str]) -> None:
        """Sinkronkan cache memori setelah retensi menghapus alert (dipanggil dari thread penulis)."""
        gone = set(ids)
        with self.lock:
            self.alerts = [a for a in self.alerts if a["id"] not in gone]

    # ---- titik baca tunggal: cache memori, lalu DB -----------------------------------------------------
    def find_alert(self, alert_id: str) -> Json | None:
        hit = next((a for a in self.alerts if a["id"] == alert_id), None)
        if hit is not None or self.repo is None:
            return hit
        return self.repo.get_alert(alert_id)

    def find_flow(self, flow_id: str) -> Json | None:
        hit = next((f for f in self.flows if f["id"] == flow_id), None)
        if hit is not None or self.repo is None:
            return hit
        return self.repo.get_flow(flow_id)

    def extra_for(self, flow_id: str) -> FlowExtra | None:
        """Detail flow: dari memori bila masih ada; kalau tidak, fitur dihitung ulang dari raw_json (DB)
        lewat InferencePipeline yang sama (hasil identik dengan saat alert dibuat bila modelnya sama)."""
        hit = self.extras.get(flow_id)
        if hit is not None or self.repo is None:
            return hit
        from app.ml.runtime import runtime  # hindari impor melingkar saat startup

        stored = self.repo.load_stored_flow(flow_id)
        if stored is None or runtime.pipeline is None:
            return None
        pred = runtime.pipeline.predict_flows([stored.raw]).predictions[0]
        return FlowExtra(
            stored.raw,
            pred.features,
            stored.probabilities,  # probabilitas yang tersimpan (model saat alert dibuat)
            stored.warnings,
            stored.ground_truth or "",
            stored.model_sha256,
        )

    def related_flows(self, flow: Json, limit: int = 12) -> list[Json]:
        mem = [
            f
            for f in self.flows
            if f["srcIp"] == flow["srcIp"] and f["id"] != flow["id"]
        ][:limit]
        if len(mem) >= limit or self.repo is None:
            return mem
        seen = {f["id"] for f in mem}
        extra = [
            f
            for f in self.repo.related(flow["srcIp"], flow["id"], limit)
            if f["id"] not in seen
        ]
        return (mem + extra)[:limit]

    # ---- dashboard: statistik & grafik dari DB (bukan cache 5000) ----------------------------------
    def db_stats(self) -> Json | None:
        """Statistik agregat dari DB, atau None bila tidak ada persistensi (unit test tanpa repo)."""
        if self.repo is None or self.writer is None:
            return None
        from app.db.session import get_session_factory
        from app.services import alert_query, traffic

        sf = get_session_factory()
        now = datetime.now(UTC)
        with sf() as s:
            series = traffic.read_traffic(s, now)
            by_class = traffic.read_class_counts(s, now)
        stats = alert_query.alert_stats(sf)
        stats["traffic"] = series
        stats["flowsByClass"] = by_class
        return stats
