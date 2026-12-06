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
