"""Preprocessing flow mentah -> matriks float32 (n, 736). Hanya numpy (tanpa scikit-learn).

Urutan meniru training (docs/PIPELINE.md §2):
  1) parse 49 kolom sebagai float64
  2) +-inf -> NaN, isi imputation_median_values lalu fallback_median_values
  3) kolom int64 harus bilangan bulat, lalu cast ke raw_feature_dtypes
  4) RobustScaler dalam FLOAT64 -> clip -> (z + c) / (2c) -> float32 di akhir
  5) OHE (kategori dicocokkan nilai) -> gabung -> urut feature_order
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from app.ml.artifacts import PipelineArtifacts

INT64_LIMIT = 2.0**63


class PipelineInputError(ValueError):
    """Input flow tidak valid. `errors` berisi detail per baris/kolom (untuk respons 422)."""

    def __init__(
        self, message: str, errors: list[dict[str, Any]] | None = None
    ) -> None:
        super().__init__(message)
        self.errors = errors or []


def _to_float(value: Any) -> float:
    if value is None:
        return math.nan
    if isinstance(value, bool):
        raise ValueError("bool tidak diterima")  # noqa: TRY004 - ditangani sebagai 422 validasi
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        return math.nan if text == "" else float(text)  # "inf", "-inf", "nan" didukung
    raise ValueError(f"tipe {type(value).__name__} tidak diterima")


def parse_raw(
    rows: Sequence[Mapping[str, Any]] | Any, art: PipelineArtifacts
) -> np.ndarray:
    """Tahap 1: list-of-dict (atau DataFrame) -> float64 (n, 49) urut raw_feature_columns."""
    if hasattr(rows, "to_dict"):
        rows = rows.to_dict("records")
    n = len(rows)
    if n == 0:
        raise PipelineInputError("batch kosong")
    missing = [c for c in art.raw_columns if any(c not in r for r in rows)]
    if missing:
        raise PipelineInputError(
            "kolom wajib hilang: " + ", ".join(missing),
            [{"column": c, "error": "missing"} for c in missing],
        )
    errors: list[dict[str, Any]] = []
    out = np.empty((n, len(art.raw_columns)), dtype=np.float64)
    for i, row in enumerate(rows):
        for j, col in enumerate(art.raw_columns):
            try:
                out[i, j] = _to_float(row[col])
            except (ValueError, TypeError) as exc:
                errors.append(
                    {
                        "row": i,
                        "column": col,
                        "value": repr(row[col]),
                        "error": str(exc),
                    }
                )
    if errors:
        raise PipelineInputError(
            f"{len(errors)} nilai tidak bisa di-parse sebagai angka", errors
        )
    return out


def int_violations(m: np.ndarray, art: PipelineArtifacts) -> list[dict[str, Any]]:
    """Tahap 3 (validasi): sel kolom int64 yang bukan bilangan bulat / di luar jangkauan int64.

    `m` sudah bebas NaN/inf (setelah imputasi).
    """
    out: list[dict[str, Any]] = []
    for col in art.int_columns:
        v = m[:, art.raw_columns.index(col)]
        bad = np.flatnonzero((v != np.floor(v)) | (np.abs(v) >= INT64_LIMIT))
        out.extend(
            {
                "row": int(i),
                "column": col,
                "value": float(v[i]),
                "error": "bukan bilangan bulat / di luar jangkauan int64",
            }
            for i in bad
        )
    return out


def impute(m: np.ndarray, art: PipelineArtifacts) -> tuple[np.ndarray, list[list[str]]]:
    """Tahap 2: +-inf -> NaN; imputation_median_values dulu, sisanya fallback_median_values."""
    m = np.where(np.isinf(m), np.nan, m)
    warnings: list[list[str]] = [[] for _ in range(m.shape[0])]
    for col, med in art.imputation_median.items():
        j = art.raw_columns.index(col)
        m[np.isnan(m[:, j]), j] = med
    for j, col in enumerate(art.raw_columns):
        nan_rows = np.flatnonzero(np.isnan(m[:, j]))
        if nan_rows.size:
            m[nan_rows, j] = art.fallback_median[col]
            for i in nan_rows:
                warnings[int(i)].append(f"fallback_median:{col}")
    return m, warnings


def _format_category(value: float, is_int: bool) -> str:
    return (
        str(int(value)) if is_int and float(value).is_integer() else repr(float(value))
    )


def preprocess(
    rows: Sequence[Mapping[str, Any]] | Any, art: PipelineArtifacts
) -> tuple[np.ndarray, list[list[str]]]:
    """Flow mentah -> (X float32 (n, 736), warnings per baris)."""
    m = parse_raw(rows, art)
    m, warnings = impute(m, art)
    bad = int_violations(m, art)
    if bad:
        first = bad[0]
        raise PipelineInputError(
            f"{len(bad)} nilai kolom int64 tidak valid (mis. baris {first['row']} "
            f"{first['column']}={first['value']})",
            bad,
        )
    # cast ke dtype config (int64 untuk kolom bulat); dihitung kembali dalam float64.
    for col in art.int_columns:
        j = art.raw_columns.index(col)
        m[:, j] = m[:, j].astype(np.int64).astype(np.float64)

    n = m.shape[0]
    pos = {name: i for i, name in enumerate(art.feature_order)}
    x = np.zeros((n, len(art.feature_order)), dtype=np.float32)

    # RobustScaler: float64 penuh, float32 baru di akhir.
    cidx = [art.raw_columns.index(c) for c in art.numeric_columns]
    z = (m[:, cidx] - art.scaler_center) / art.scaler_scale
    z = np.clip(z, -art.clip_range, art.clip_range)
    scaled = ((z + art.clip_range) / (2.0 * art.clip_range)).astype(np.float32)
    x[:, [pos[c] for c in art.numeric_columns]] = scaled

    # One-hot: kategori dicocokkan nilai (float); tak dikenal -> semua 0 + warning.
    offset = 0
    for col in art.categorical_columns:
        cats = art.categories[col]
        lookup = {v: k for k, v in enumerate(cats)}
        is_int = art.raw_dtypes[col] == "int64"
        values = m[:, art.raw_columns.index(col)]
        for i in range(n):
            k = lookup.get(float(values[i]))
            if k is None:
                warnings[i].append(
                    f"unknown_category:{col}={_format_category(values[i], is_int)}"
                )
            else:
                x[i, pos[art.ohe_feature_names[offset + k]]] = 1.0
        offset += len(cats)
    return x, warnings
