"""Data masukan renderer PDF. Murni data (tanpa akses store/LLM) supaya render mudah diuji."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import numpy as np

WIB = timezone(timedelta(hours=7), "WIB")  # Asia/Jakarta, tanpa DST; tidak butuh tzdata
Json = dict[str, Any]


@dataclass(frozen=True)
class ReportMeta:
    incident_id: str
    version: int
    created_at: datetime
    created_by: str | None = None
    provider: str | None = None
    model: str | None = None
    ai_generated: bool = False
    fallback_reason: str | None = None
    language: str = "en"

    @property
    def created_utc(self) -> datetime:
        return self.created_at.astimezone(UTC)

    @property
    def created_wib(self) -> datetime:
        return self.created_at.astimezone(WIB)


@dataclass(frozen=True)
class ImageSpec:
    """Parameter citra dari image_config.json (dibaca dari artefak, bukan hardcode)."""

    rows: int = 36
    cols: int = 36
    colormap: str = "viridis"
    n_features: int = 736
    block_size: int = 2
    zone_grid: int = 12
    zone_pixels: int = 24
    n_important: int = 144
    n_regular: int = 592
    n_padding: int = 128
    lut: np.ndarray | None = None  # (N, 3) uint8, untuk legenda skala warna


@dataclass(frozen=True)
class AlertSnapshot:
    """Fakta alert untuk laporan. `ground_truth` HANYA untuk bagian evaluasi replay; tidak pernah ke LLM."""

    alert_id: str
    timestamp: str
    status: str
    predicted_class: str
    confidence: float
    severity: str
    top3: list[tuple[str, float]]
    flow: Json
    data_source: str  # replay | mock | sensor
    reliability: Json
    pipeline_warnings: list[str] = field(default_factory=list)
    image: np.ndarray | None = None  # (36, 36, 3) uint8 dari pipeline backend
    image_spec: ImageSpec = field(default_factory=ImageSpec)
    ground_truth: str | None = None

    @property
    def synthetic(self) -> bool:
        return self.data_source != "sensor"
