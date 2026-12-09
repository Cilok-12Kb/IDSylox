"""Pembaca CSV replay. Mendukung golden_test_raw.csv dan sampel test set.

Kolom: test_row_index, 49 fitur mentah, Attack_Label (indeks kelas "0".."9" ATAU nama kelas). Nilai inf
boleh tertulis "inf". Baris dengan pecahan di kolom int64 / nilai tak terbaca DILEWATI + warning.
Urutan diacak SEKALI dengan seed tetap.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.core.config import BACKEND_DIR, Settings
from app.ml.artifacts import ArtifactError, PipelineArtifacts
from app.ml.preprocess import PipelineInputError, impute, int_violations, parse_raw

logger = logging.getLogger("idsylox.replay")
SAMPLE_CSV = BACKEND_DIR / "data" / "replay" / "replay_test_sample.csv"
GOLDEN_CSV = "golden_test_raw.csv"
LABEL_COLUMN = "Attack_Label"


@dataclass
class ReplayData:
    path: Path
    fallback: bool
    rows: list[dict[str, str]]
    labels: list[str]  # ground truth (nama kelas), sejajar dengan rows
    skipped: int
    class_distribution: dict[str, int] = field(default_factory=dict)


def resolve_replay_path(
    settings: Settings, art: PipelineArtifacts
) -> tuple[Path, bool]:
    """(path, fallback?). REPLAY_CSV > sampel test set > golden_test_raw.csv (+ WARNING)."""
    if settings.replay_csv:
        p = Path(settings.replay_csv)
        p = p if p.is_absolute() else BACKEND_DIR / p
        if not p.is_file():
            raise ArtifactError(f"REPLAY_CSV tidak ditemukan: {p}")
        return p, False
    if SAMPLE_CSV.is_file():
        return SAMPLE_CSV, False
    fallback = art.root / GOLDEN_CSV
    logger.warning(
        "REPLAY FALLBACK: %s tidak ada; memakai %s (hanya %s baris golden). Letakkan sampel test set di "
        "lokasi itu atau set REPLAY_CSV.",
        SAMPLE_CSV,
        fallback,
        "196",
    )
    return fallback, True


def _label_name(value: str, class_names: list[str]) -> str:
    text = value.strip()
    if text.isdigit() and int(text) < len(class_names):
        return class_names[int(text)]
    if text in class_names:
        return text
    raise ValueError(f"label tidak dikenal: {value!r}")


def _row_problem(row: dict[str, str], art: PipelineArtifacts) -> str | None:
    try:
        m = parse_raw([row], art)
    except PipelineInputError as exc:
        return str(exc)
    m, _ = impute(m, art)
    bad = int_violations(m, art)
    return (
        f"{bad[0]['column']}={bad[0]['value']} (bukan bilangan bulat)" if bad else None
    )


def load_replay(
    path: Path, art: PipelineArtifacts, seed: int, fallback: bool = False
) -> ReplayData:
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            header = list(reader.fieldnames or [])
            raw = list(reader)
    except OSError as exc:
        raise ArtifactError(f"Tidak bisa membaca CSV replay {path}: {exc}") from exc
    missing = [c for c in [*art.raw_columns, LABEL_COLUMN] if c not in header]
    if missing:
        raise ArtifactError(
            f"CSV replay {path.name} tidak punya kolom: {', '.join(missing)}"
        )

    rows: list[dict[str, str]] = []
    labels: list[str] = []
    skipped = 0
    for i, row in enumerate(raw):
        try:
            label = _label_name(row[LABEL_COLUMN], art.class_names)
        except ValueError as exc:
            problem: str | None = str(exc)
        else:
            problem = _row_problem(row, art)
        if problem:
            skipped += 1
            if skipped <= 5:
                logger.warning("replay: baris %d dilewati: %s", i + 2, problem)
            continue
        rows.append(row)
        labels.append(label)
    if skipped > 5:
        logger.warning("replay: total %d baris dilewati", skipped)
    if not rows:
        raise ArtifactError(f"CSV replay {path.name} tidak punya baris valid")

    order = np.random.default_rng(seed).permutation(
        len(rows)
    )  # diacak SEKALI, seed tetap
    rows = [rows[k] for k in order]
    labels = [labels[k] for k in order]
    counts = {c: labels.count(c) for c in art.class_names if c in labels}
    return ReplayData(
        path=path,
        fallback=fallback,
        rows=rows,
        labels=labels,
        skipped=skipped,
        class_distribution=counts,
    )
