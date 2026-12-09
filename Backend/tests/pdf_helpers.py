"""Helper test PDF: snapshot/laporan/meta sintetis + ekstraksi teks."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pypdf

from app.llm.schemas import (
    EvidenceItem,
    IncidentReport,
    RecommendedAction,
    TimelineEntry,
)
from app.reports.model import AlertSnapshot, ImageSpec, ReportMeta
from app.reports.reliability import build_reliability

CTX: dict[str, Any] = {
    "prediction": {"class": "Fuzzers", "confidence": 0.43, "top3": []},
    "modelPerformanceForPredictedClass": {
        "class": "Fuzzers",
        "support": 3304,
        "precision": 0.67,
        "recall": 0.93,
        "f1": 0.78,
        "prAuc": 0.79,
        "mostConfusedWith": "Backdoor",
    },
    "pipelineWarnings": [],
    "displayFieldsSynthetic": True,
    "knownModelLimitations": {"note": "x"},
    "heuristicContributions": {"topNumeric": [{"feature": "MAX_TTL"}]},
}


def snap(
    source: str = "replay",
    truth: str | None = "Backdoor",
    image: bool = True,
    **over: Any,
) -> AlertSnapshot:
    lut = np.stack([np.arange(256)] * 3, axis=1).astype(np.uint8)
    base: dict[str, Any] = {
        "alert_id": "alert-0044",
        "timestamp": "2026-01-01T00:00:00Z",
        "status": "new",
        "predicted_class": "Fuzzers",
        "confidence": 0.43,
        "severity": "low",
        "top3": [("Fuzzers", 0.43), ("Backdoor", 0.24), ("Exploits", 0.21)],
        "flow": {
            "srcIp": "192.168.56.117",
            "srcPort": 64282,
            "dstIp": "192.168.56.102",
            "dstPort": 179,
            "protocol": "TCP",
            "inBytes": 135622,
            "outBytes": 1056,
            "inPkts": 112,
            "outPkts": 26,
            "durationMs": 2758,
        },
        "data_source": source,
        "reliability": build_reliability(CTX),
        "image": np.random.default_rng(1).integers(0, 255, (36, 36, 3), dtype=np.uint8)
        if image
        else None,
        "image_spec": ImageSpec(lut=lut),
        "ground_truth": truth,
    }
    base.update(over)
    return AlertSnapshot(**base)


def report(**over: Any) -> IncidentReport:
    base: dict[str, Any] = {
        "title": "Possible Fuzzers activity (low confidence)",
        "summary": "Ringkasan **tebal** dan `kode`.",
        "severity": "low",
        "timeline": [TimelineEntry(time="2026-01-01T00:00:00Z", event="event")],
        "affectedHosts": ["192.168.56.102"],
        "evidence": [
            EvidenceItem(source="prediction", description="d"),
            EvidenceItem(source="model_metrics", description="m"),
        ],
        "recommendedActions": [
            RecommendedAction(
                order=1, action="`sudo ss -tulpn`", labEnvironment=True, rationale="r"
            )
        ],
        "modelLimitations": "Batas model.",
        "analystNotes": "",
    }
    base.update(over)
    return IncidentReport(**base)


def meta(lang: str = "en", ai: bool = True) -> ReportMeta:
    return ReportMeta(
        incident_id="INC-0002",
        version=3,
        created_at=datetime(2026, 12, 8, 5, 0, 0, tzinfo=UTC),
        provider="ollama" if ai else None,
        model="qwen3.5:4b" if ai else None,
        ai_generated=ai,
        fallback_reason=None if ai else "timeout",
        language=lang,
    )


def text_of(pdf: bytes) -> str:
    return "\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(pdf)).pages)
