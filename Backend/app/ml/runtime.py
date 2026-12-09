"""Status & instance pipeline inferensi (satu per proses).

`start()` memuat artefak (cek SHA-256), model, warm-up, dan benchmark latensi SEKALI. Idempoten:
pemanggilan berikutnya (mis. TestClient per test) tidak memuat ulang.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Literal

import numpy as np

from app.ml.artifacts import ArtifactError, load_pipeline_artifacts
from app.ml.model import CnnModel
from app.ml.pipeline import InferencePipeline

logger = logging.getLogger("idsylox.runtime")
ModelStatus = Literal["loading", "ready", "error"]
DEVICE = "backend-cpu"


class Runtime:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.status: ModelStatus = "loading"
        self.error: str | None = None
        self.pipeline: InferencePipeline | None = None
        self.latency_ms: dict[int, float] = {}

    def start(self) -> None:
        """Sinkron (blokir): panggil lewat `asyncio.to_thread`. Gagal -> ArtifactError, app tidak start."""
        with self._lock:
            if self.status == "ready":
                return
            self.status, self.error = "loading", None
            try:
                art = load_pipeline_artifacts()
                model = CnnModel(art)
                images = np.load(
                    art.root / "golden_test_images_uint8.npy", allow_pickle=False
                )
                self.latency_ms = model.warm_up_and_benchmark(images)
                self.pipeline = InferencePipeline(art, model)
            except Exception as exc:
                self.status, self.error = "error", str(exc)
                logger.error("model gagal dimuat: %s", exc)
                if isinstance(exc, ArtifactError):
                    raise
                raise ArtifactError(f"Pipeline inferensi gagal dimuat: {exc}") from exc
            self.status = "ready"
            logger.info(
                "model ready device=%s batch1=%.2fms batch64=%.2fms",
                DEVICE,
                self.latency_ms[1],
                self.latency_ms[64],
            )

    def latency(self) -> dict[str, Any] | None:
        """Latensi resmi hasil benchmark startup (median, ms). None bila belum diukur."""
        if not self.latency_ms:
            return None
        return {
            "valueMs": round(self.latency_ms[1], 2),
            "batch64Ms": round(self.latency_ms[64], 2),
            "device": DEVICE,
        }


runtime = Runtime()
