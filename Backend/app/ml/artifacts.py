"""Pembaca artefak model (read-only). Tidak mengimpor TensorFlow."""

from __future__ import annotations

import csv
import json
import logging
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger("idsylox.artifacts")


class ArtifactError(RuntimeError):
    """Artefak hilang atau rusak."""


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ArtifactError(f"Tidak bisa membaca {path.name}: {exc}") from exc


def _read_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except OSError as exc:
        raise ArtifactError(f"Tidak bisa membaca {path.name}: {exc}") from exc


def artifact_dir() -> Path:
    return get_settings().artifact_path


@lru_cache
def model_config() -> dict[str, Any]:
    return _read_json(artifact_dir() / "model_config.json")


@lru_cache
def image_config() -> dict[str, Any]:
    return _read_json(artifact_dir() / "image_config.json")


@lru_cache
def manifest() -> dict[str, Any]:
    return _read_json(artifact_dir() / "manifest.json")


def class_names() -> list[str]:
    """Urutan kelas model (model_config.json['class_names'])."""
    return list(model_config()["class_names"])


@lru_cache
def feature_ranking_names() -> list[str]:
    """Nama fitur terurut menurut ranking (sama dengan urutan pixelMap di frontend)."""
    rows = _read_csv(artifact_dir() / "feature_ranking.csv")
    return [r["feature_name"] for r in rows]


@lru_cache
def preprocessing_n_features() -> int:
    cfg = _read_json(artifact_dir() / "preprocessing_config.json")
    return int(cfg["n_features"])


@lru_cache
def keras_layers() -> list[dict[str, Any]]:
    """Daftar layer dari config.json di dalam file .keras (zip) tanpa TensorFlow."""
    path = artifact_dir() / model_config()["model_file"]
    try:
        with zipfile.ZipFile(path) as zf:
            cfg = json.loads(zf.read("config.json"))
    except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        raise ArtifactError(f"Tidak bisa membaca config model: {exc}") from exc
    return list(cfg["config"]["layers"])


def read_csv(name: str) -> list[dict[str, str]]:
    return _read_csv(artifact_dir() / name)


def read_json(name: str) -> Any:
    return _read_json(artifact_dir() / name)


# --------------------------------------------------------------------------------------
# Bundel artefak untuk pipeline inferensi (B2): dimuat & divalidasi SEKALI saat startup.
# --------------------------------------------------------------------------------------
import hashlib
from dataclasses import dataclass

import numpy as np


def feature_order_hash(feature_order: list[str]) -> str:
    """SHA-256 hex dari "\\n".join(feature_order) (UTF-8). Sama dengan build-pixel-map.mjs."""
    return hashlib.sha256("\n".join(feature_order).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest_hashes(root: Path) -> list[str]:
    """Daftar masalah (kosong = semua cocok dengan manifest.json)."""
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return ["manifest.json hilang"]
    files = _read_json(manifest_path)["files"]
    problems: list[str] = []
    for name, meta in files.items():
        path = root / name
        if not path.is_file():
            problems.append(f"{name}: hilang")
        elif _sha256_file(path) != meta["sha256"]:
            problems.append(f"{name}: SHA-256 tidak cocok dengan manifest.json")
    return problems


@dataclass(frozen=True)
class PipelineArtifacts:
    """Semua parameter pipeline, hasil baca JSON/npy (tanpa scikit-learn)."""

    root: Path
    class_names: list[str]
    feature_order: list[str]
    feature_hash: str
    raw_columns: list[str]
    raw_dtypes: dict[str, str]
    int_columns: list[str]
    imputation_median: dict[str, float]
    fallback_median: dict[str, float]
    numeric_columns: list[str]
    scaler_center: np.ndarray  # float64 (42,)
    scaler_scale: np.ndarray  # float64 (42,)
    clip_range: float
    categorical_columns: list[str]
    categories: dict[
        str, list[float]
    ]  # nilai kategori sebagai float (cocok nilai & tipe)
    ohe_feature_names: list[str]
    optional_display_columns: list[str]
    pixel_source_index: np.ndarray  # int64 (1296,)
    pad_index: int
    lut: np.ndarray  # uint8 (N, 3)
    lut_n: int
    img_rows: int
    img_cols: int
    model_path: Path
    important_gain: dict[str, float]  # fitur tier important -> importance_gain
    model_cfg: dict[str, Any]


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ArtifactError(msg)


def load_pipeline_artifacts(root: Path | None = None) -> PipelineArtifacts:
    """Muat & validasi semua artefak pipeline. Gagal -> ArtifactError (app tidak start)."""
    root = root or artifact_dir()
    problems = verify_manifest_hashes(root)
    if problems:
        raise ArtifactError("Artefak model tidak valid: " + "; ".join(problems))

    pre = _read_json(root / "preprocessing_config.json")
    img = _read_json(root / "image_config.json")
    mdl = _read_json(root / "model_config.json")

    order = list(pre["feature_order"])
    _require(
        len(order) == pre["n_features"] == img["n_features"] == 736,
        "jumlah fitur bukan 736",
    )
    _require(
        order == list(img["feature_order"]),
        "feature_order preprocessing != image_config",
    )
    _require(
        list(pre["class_names"]) == list(mdl["class_names"]),
        "class_names preprocessing != model",
    )

    raw_cols = list(pre["raw_feature_columns"])
    dtypes = dict(pre["raw_feature_dtypes"])
    _require(set(raw_cols) == set(dtypes), "raw_feature_columns != raw_feature_dtypes")
    _require(set(dtypes.values()) <= {"int64", "float64"}, "dtype mentah tak didukung")

    scaler = pre["robust_scaler"]
    num_cols = list(scaler["columns"])
    _require(
        num_cols == list(pre["numeric_cols_scale"]),
        "kolom scaler != numeric_cols_scale",
    )
    center = np.asarray(scaler["center"], dtype=np.float64)
    scale = np.asarray(scaler["scale"], dtype=np.float64)
    _require(
        center.shape == scale.shape == (len(num_cols),), "bentuk center/scale salah"
    )

    cat_cols = list(pre["categorical_cols_ohe"])
    cats = {
        c: [float(v) for v in pre["onehot_encoder"]["categories"][c]] for c in cat_cols
    }
    ohe_names = list(pre["onehot_encoder"]["feature_names"])
    _require(
        sum(len(v) for v in cats.values()) == len(ohe_names),
        "jumlah kategori OHE tidak konsisten",
    )
    _require(
        set(num_cols) | set(ohe_names) == set(order), "numerik+OHE != feature_order"
    )
    _require(
        set(num_cols) | set(cat_cols) == set(raw_cols),
        "numerik+kategorikal != raw_feature_columns",
    )

    psi = np.load(root / img["pixel_source_index_file"], allow_pickle=False)
    lut = np.load(root / img["colormap_lut_file"], allow_pickle=False)
    rows, cols, pad = int(img["img_rows"]), int(img["img_cols"]), int(img["pad_index"])
    _require(psi.shape == (rows * cols,), f"pixel_source_index shape {psi.shape}")
    _require(
        0 <= int(psi.min()) and int(psi.max()) <= pad == len(order),
        "pixel_source_index di luar jangkauan",
    )
    _require(
        lut.shape == (int(img["colormap_N"]), 3) and lut.dtype == np.uint8,
        "LUT colormap tidak valid",
    )

    ranking = _read_csv(root / "feature_ranking.csv")
    gain = {
        r["feature_name"]: float(r["importance_gain"])
        for r in ranking
        if r["tier"] == "important"
    }
    display = [c for c in pre["dropped_columns"] if c.startswith(("IPV4", "FLOW_"))]

    return PipelineArtifacts(
        root=root,
        class_names=list(mdl["class_names"]),
        feature_order=order,
        feature_hash=feature_order_hash(order),
        raw_columns=raw_cols,
        raw_dtypes=dtypes,
        int_columns=[c for c in raw_cols if dtypes[c] == "int64"],
        imputation_median={
            k: float(v) for k, v in pre["imputation_median_values"].items()
        },
        fallback_median={k: float(v) for k, v in pre["fallback_median_values"].items()},
        numeric_columns=num_cols,
        scaler_center=center,
        scaler_scale=scale,
        clip_range=float(pre["robust_clip_range"]),
        categorical_columns=cat_cols,
        categories=cats,
        ohe_feature_names=ohe_names,
        optional_display_columns=display,
        pixel_source_index=psi.astype(np.int64),
        pad_index=pad,
        lut=lut,
        lut_n=int(img["colormap_N"]),
        img_rows=rows,
        img_cols=cols,
        model_path=root / mdl["model_file"],
        important_gain=gain,
        model_cfg=mdl,
    )


@lru_cache
def pipeline_artifacts() -> PipelineArtifacts:
    return load_pipeline_artifacts()
