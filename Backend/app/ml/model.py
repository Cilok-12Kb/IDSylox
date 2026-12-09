"""Model CNN (.keras): dimuat sekali, CPU saja, inferensi thread-safe dan tidak memblokir event loop."""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from typing import Any

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # SEBELUM TensorFlow diimpor: CPU saja
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np

from app.ml.artifacts import ArtifactError, PipelineArtifacts

logger = logging.getLogger("idsylox.model")


def normalize_images(images_uint8: np.ndarray) -> np.ndarray:
    """model_config.input_preprocessing: float32 / 255.0 lalu (x - 0.5) / 0.5."""
    x = images_uint8.astype(np.float32) / np.float32(255.0)
    return ((x - np.float32(0.5)) / np.float32(0.5)).astype(np.float32)


def softmax(logits: np.ndarray) -> np.ndarray:
    """Softmax float32 lalu renormalisasi (jumlah tepat 1)."""
    z = logits.astype(np.float32)
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    p = e / e.sum(axis=1, keepdims=True)
    return (p / p.sum(axis=1, keepdims=True)).astype(np.float32)


class CnnModel:
    """Pembungkus model Keras. `predict` aman dipanggil bersamaan (lock)."""

    def __init__(self, art: PipelineArtifacts) -> None:
        try:
            import keras

            keras.config.disable_interactive_logging()
            self._model: Any = keras.models.load_model(art.model_path, compile=False)
        except Exception as exc:
            raise ArtifactError(
                f"Gagal memuat model {art.model_path.name}: {exc}"
            ) from exc
        expected = tuple(art.model_cfg["input_shape"])
        if tuple(self._model.input_shape[1:]) != expected:
            raise ArtifactError(
                f"input_shape model {self._model.input_shape} != {expected}"
            )
        self._lock = threading.Lock()
        self.latency_ms: dict[int, float] = {}

    def predict(self, images_uint8: np.ndarray, batch_size: int = 64) -> np.ndarray:
        """uint8 (n,36,36,3) -> probabilitas float32 (n, kelas). Sinkron; panggil via thread pool."""
        x = normalize_images(images_uint8)
        parts: list[np.ndarray] = []
        with self._lock:
            for s in range(0, len(x), batch_size):
                parts.append(
                    np.asarray(self._model.predict_on_batch(x[s : s + batch_size]))
                )
        logits = np.concatenate(parts, axis=0)
        if not np.isfinite(logits).all():
            raise RuntimeError("logit model tidak finite")
        return softmax(logits)

    async def apredict(self, images_uint8: np.ndarray) -> np.ndarray:
        return await asyncio.to_thread(self.predict, images_uint8)

    def warm_up_and_benchmark(
        self, images_uint8: np.ndarray, runs: int = 20
    ) -> dict[int, float]:
        """Warm-up lalu ukur median latensi CPU (ms) untuk batch 1 dan 64 (inferensi saja)."""
        for bs in (1, 64):
            x = normalize_images(images_uint8[np.arange(bs) % len(images_uint8)])
            for _ in range(3):
                self._model.predict_on_batch(x)
            times = []
            for _ in range(runs):
                t0 = time.perf_counter()
                self._model.predict_on_batch(x)
                times.append((time.perf_counter() - t0) * 1000)
            self.latency_ms[bs] = float(np.median(times))
        logger.info(
            "latency backend-cpu batch1=%.2fms batch64=%.2fms",
            self.latency_ms[1],
            self.latency_ms[64],
        )
        return self.latency_ms
