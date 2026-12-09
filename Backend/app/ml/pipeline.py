"""Pipeline inferensi lengkap: flow mentah -> 736 fitur -> citra -> CNN -> prediksi."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.ml.artifacts import PipelineArtifacts
from app.ml.image import to_images
from app.ml.model import CnnModel
from app.ml.preprocess import PipelineInputError, preprocess

MAX_BATCH = 1024
TOP_K_CONTRIBUTIONS = 8
HEURISTIC_LABEL = "heuristic"


@dataclass
class FlowPrediction:
    predicted_class: str
    confidence: float
    probabilities: list[float]
    features: np.ndarray  # float32 (736,)
    warnings: list[str] = field(default_factory=list)


@dataclass
class BatchResult:
    class_names: list[str]
    predictions: list[FlowPrediction]


class InferencePipeline:
    def __init__(self, art: PipelineArtifacts, model: CnnModel) -> None:
        self.art = art
        self.model = model
        pos = {n: i for i, n in enumerate(art.feature_order)}
        num_imp = [c for c in art.numeric_columns if c in art.important_gain]
        total = sum(art.important_gain[c] for c in num_imp) or 1.0
        self._num_names = num_imp
        self._num_idx = np.array([pos[c] for c in num_imp], dtype=np.int64)
        self._num_weight = np.array(
            [art.important_gain[c] / total for c in num_imp], dtype=np.float64
        )
        ohe_imp = [c for c in art.ohe_feature_names if c in art.important_gain]
        self._ohe_names = ohe_imp
        self._ohe_idx = np.array([pos[c] for c in ohe_imp], dtype=np.int64)

    def _check_batch(self, n: int) -> None:
        if n < 1 or n > MAX_BATCH:
            raise PipelineInputError(f"jumlah flow harus 1..{MAX_BATCH}, dapat {n}")

    def _assemble(
        self, x: np.ndarray, probs: np.ndarray, warnings: list[list[str]]
    ) -> BatchResult:
        names = self.art.class_names
        preds = [
            FlowPrediction(
                predicted_class=names[int(p.argmax())],
                confidence=float(p.max()),
                probabilities=[float(v) for v in p],
                features=x[i],
                warnings=warnings[i],
            )
            for i, p in enumerate(probs)
        ]
        return BatchResult(class_names=list(names), predictions=preds)

    def predict_flows(self, rows: Sequence[Mapping[str, Any]] | Any) -> BatchResult:
        """Sinkron (blokir). Dari kode async gunakan `apredict_flows`."""
        n = len(rows)
        self._check_batch(n)
        x, warnings = preprocess(rows, self.art)
        probs = self.model.predict(to_images(x, self.art))
        return self._assemble(x, probs, warnings)

    async def apredict_flows(
        self, rows: Sequence[Mapping[str, Any]] | Any
    ) -> BatchResult:
        """Preprocess + inferensi di thread pool agar event loop tidak terblokir."""
        return await asyncio.to_thread(self.predict_flows, rows)

    def explain_heuristic(self, features: np.ndarray) -> dict[str, Any]:
        """Heuristik (BUKAN explainability): numerik important paling menyimpang dari median.

        skor = |nilai_terskala - 0.5| * importance_gain ternormalisasi; 8 teratas.
        Kategorikal important yang aktif (OHE = 1) dikembalikan terpisah, tanpa skor.
        """
        v = features[self._num_idx].astype(np.float64)
        score = np.abs(v - 0.5) * self._num_weight
        order = np.argsort(-score, kind="stable")[:TOP_K_CONTRIBUTIONS]
        top = [
            {
                "feature": self._num_names[k],
                "value": float(v[k]),
                "score": float(score[k]),
            }
            for k in order
            if score[k] > 0
        ]
        active = [
            self._ohe_names[k] for k in np.flatnonzero(features[self._ohe_idx] == 1.0)
        ]
        return {
            "label": HEURISTIC_LABEL,
            "topContributions": top,
            "activeCategorical": active,
        }
