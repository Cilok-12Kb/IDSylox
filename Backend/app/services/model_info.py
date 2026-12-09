"""Membentuk ModelInfo (halaman Model) dari artefak ASLI. Semua angka dibaca dari file."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.ml import artifacts as art
from app.services.model_layers import layer_table

logger = logging.getLogger("idsylox.model_info")
DATASET_INFO = Path(__file__).resolve().parents[1] / "core" / "dataset_info.json"


def dataset_info() -> dict[str, Any]:
    return json.loads(DATASET_INFO.read_text(encoding="utf-8"))


def validate_dataset_info() -> None:
    """Peringatkan bila test di dataset_info.json tidak sama dengan n_test model."""
    n_test = art.model_config()["test_metrics"]["n_test"]
    if dataset_info()["test"] != n_test:
        logger.warning(
            "dataset_info.test=%s berbeda dari model_config n_test=%s",
            dataset_info()["test"],
            n_test,
        )


def _diagnosis(names: list[str]) -> list[dict[str, Any]]:
    rows = {r["kelas"]: r for r in art.read_csv("diagnosis_per_attack_class.csv")}
    out = []
    for c in names:
        if c not in rows:
            continue
        d = rows[c]
        other = d["paling sering tertukar dg"]
        out.append(
            {
                "attackClass": c,
                "nTest": int(d["n_test"]),
                "correctPct": float(d["benar (%)"]),
                "passedAsBenignPct": float(d["lolos sbg Benign (%)"]),
                "confusedToOtherAttackPct": float(d["salah ke serangan lain (%)"]),
                "mostConfusedWith": other if other in names else None,
            }
        )
    return out


def _representation(ic: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "adaptive-resolution flow-as-image",
        "imgRows": ic["img_rows"],
        "imgCols": ic["img_cols"],
        "channels": ic["channels"],
        "colormap": ic["colormap"],
        "mappingHash": ic["config_hash"],
        "importantZone": {
            "gridSize": ic["important_zone_grid_size"],
            "pixels": ic["important_zone_pixels"],
        },
        "blockSize": ic["block_size"],
        "nImportantFeatures": ic["n_important_features"],
        "nRegularFeatures": ic["n_regular_features"],
        "nPaddingPixels": ic["n_padding_pixels"],
        "nFeatures": ic["n_features"],
    }


@lru_cache
def _static_model_info() -> dict[str, Any]:
    """Bagian statis dari artefak (tanpa latensi, yang berasal dari benchmark startup)."""
    mc, ic, mf = art.model_config(), art.image_config(), art.manifest()
    names = list(mc["class_names"])
    tm = mc["test_metrics"]
    model_file = mc["model_file"]
    size = (get_settings().artifact_path / model_file).stat().st_size

    per_class = {r["class"]: r for r in art.read_csv(mc["per_class_metrics_file"])}
    metrics = [
        {
            "attackClass": c,
            "precision": float(per_class[c]["precision"]),
            "recall": float(per_class[c]["recall"]),
            "f1": float(per_class[c]["f1"]),
            "support": int(per_class[c]["support"]),
            "prAuc": float(per_class[c]["pr_auc"]),
        }
        for c in names
    ]
    cm = {r[""]: r for r in art.read_csv(mc["confusion_matrix_file"])}
    confusion = [[int(cm[a][p]) for p in names] for a in names]

    ds = dataset_info()
    total = int(mc["architecture"]["n_params"])
    return {
        "classNames": names,
        "name": "CNN multiclass NF-UNSW-NB15-v3",
        "version": mf["files"][model_file]["sha256"][:8],
        "framework": f"TensorFlow {mc['versions']['tensorflow']} / Keras {mc['versions']['keras']}",
        "fileName": model_file,
        "fileSizeMb": round(size / 1_000_000, 2),
        "trainedAt": mf["generated_at"],
        "latency": {
            "valueMs": mc["inference_benchmark_training_device"]["batch_1_ms"],
            "device": "training-gpu",
        },  # diganti di build_model_info()
        "dataset": {
            "name": "NF-UNSW-NB15-v3",
            "samples": ds["rowsAfterDedup"],
            "train": ds["train"],
            "validation": ds["validation"],
            "test": ds["test"],
            "features": art.preprocessing_n_features(),
        },
        "architecture": {
            "input": " × ".join(str(x) for x in mc["input_shape"])
            + " (adaptive-resolution flow-as-image)",
            "layers": layer_table(total),
            "totalParams": total,
        },
        "metrics": metrics,
        "overall": {
            "accuracy": tm["accuracy"],
            "macroPrecision": sum(m["precision"] for m in metrics) / len(metrics),
            "macroRecall": sum(m["recall"] for m in metrics) / len(metrics),
            "macroF1": tm["macro_f1"],
        },
        "confusion": confusion,
        "extra": {
            "headline": {
                "weightedF1": tm["weighted_f1"],
                "mcc": tm["mcc"],
                "rocAucOvrMacro": tm["roc_auc_ovr_macro"],
                "prAucMacro": tm["pr_auc_macro"],
                "epochs": tm["epochs"],
                "trainTimeSec": tm["train_time_sec"],
            },
            "diagnosis": _diagnosis(names),
            "representation": _representation(ic),
        },
    }


def build_model_info() -> dict[str, Any]:
    """ModelInfo lengkap. Latensi = benchmark CPU backend saat startup (batch 1 & 64), bukan angka training."""
    from app.ml.runtime import runtime  # impor lokal: runtime memuat TensorFlow

    info = {**_static_model_info()}
    measured = runtime.latency()
    if measured is not None:
        info["latency"] = measured
    return info
