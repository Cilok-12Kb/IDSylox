"""Tabel layer dari config .keras (zip). Shape & jumlah param dihitung dari konfigurasi, tanpa TensorFlow."""

from __future__ import annotations

import logging
from typing import Any

from app.ml import artifacts as art

logger = logging.getLogger("idsylox.model_layers")

_LABEL = {
    "InputLayer": "Input",
    "Conv2D": "Conv2D",
    "BatchNormalization": "BatchNorm",
    "Activation": "Activation",
    "MaxPooling2D": "MaxPooling2D",
    "GlobalAveragePooling2D": "GlobalAvgPool2D",
    "Dropout": "Dropout",
    "Dense": "Dense",
}


def _detail(cls: str, cfg: dict[str, Any]) -> str:
    if cls == "Conv2D":
        return f" {cfg['filters']} · " + "×".join(str(x) for x in cfg["kernel_size"])
    if cls == "Dense":
        return f" {cfg['units']} · {cfg['activation']}"
    if cls == "Dropout":
        return f" {cfg['rate']}"
    if cls == "Activation":
        return f" {cfg['activation']}"
    if cls == "MaxPooling2D":
        return " " + "×".join(str(x) for x in cfg["pool_size"])
    return ""


def layer_table(total_params: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    shape: list[Any] = [None, *art.model_config()["input_shape"]]
    ch = shape[-1]
    for layer in art.keras_layers():
        cfg, cls = layer["config"], layer["class_name"]
        params = 0
        if cls == "InputLayer":
            shape = list(cfg["batch_shape"])
            ch = shape[-1]
        elif cls == "Conv2D":
            kh, kw = cfg["kernel_size"]
            params = kh * kw * ch * cfg["filters"] + (
                cfg["filters"] if cfg.get("use_bias", True) else 0
            )
            ch = cfg["filters"]
            shape = [None, shape[1], shape[2], ch]  # padding='same', stride 1
        elif cls == "BatchNormalization":
            params = 4 * ch
        elif cls == "MaxPooling2D":
            ph, pw = cfg["pool_size"]
            shape = [None, shape[1] // ph, shape[2] // pw, ch]
        elif cls == "GlobalAveragePooling2D":
            shape = [None, ch]
        elif cls == "Dense":
            params = shape[-1] * cfg["units"] + (
                cfg["units"] if cfg.get("use_bias", True) else 0
            )
            shape = [None, cfg["units"]]
        rows.append(
            {
                "name": cfg["name"],
                "type": _LABEL.get(cls, cls) + _detail(cls, cfg),
                "output": " × ".join(str(d) for d in shape[1:]),
                "params": params,
            }
        )
    if sum(r["params"] for r in rows) != total_params:
        logger.warning(
            "jumlah param layer %s != n_params %s",
            sum(r["params"] for r in rows),
            total_params,
        )
    return rows
