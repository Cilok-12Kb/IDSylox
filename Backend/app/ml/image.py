"""Vektor fitur (n, 736) -> citra uint8 (n, 36, 36, 3) via pixel_source_index + LUT viridis.

Rumus (image_config.transform_formula), aritmetika float32:
  X_pad = [X | 0]; gray = X_pad[:, pixel_source_index]
  idx = trunc(clip(gray, 0, 1) * N); idx == N -> N-1; rgb = LUT[idx]
"""

from __future__ import annotations

import numpy as np

from app.ml.artifacts import PipelineArtifacts


def to_images(x: np.ndarray, art: PipelineArtifacts) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 2 or x.shape[1] != art.pad_index:
        raise ValueError(f"X harus (n, {art.pad_index}), dapat {x.shape}")
    x_pad = np.concatenate([x, np.zeros((x.shape[0], 1), dtype=np.float32)], axis=1)
    gray = x_pad[:, art.pixel_source_index]
    n_levels = np.float32(art.lut_n)
    idx = (np.clip(gray, np.float32(0.0), np.float32(1.0)) * n_levels).astype(
        np.int64
    )  # trunc
    idx = np.minimum(idx, art.lut_n - 1)
    rgb = art.lut[idx]  # (n, 1296, 3) uint8
    return rgb.reshape(x.shape[0], art.img_rows, art.img_cols, 3)
