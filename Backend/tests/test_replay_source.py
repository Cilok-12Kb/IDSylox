"""Loader replay: dua format CSV, urutan acak seed tetap, baris pecahan dilewati, fallback + WARNING."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

import pandas as pd
import pytest

from app.core.config import Settings
from app.ml.artifacts import PipelineArtifacts, load_pipeline_artifacts
from app.services import replay_source
from app.services.replay_source import load_replay, resolve_replay_path


@pytest.fixture(scope="module")
def art() -> PipelineArtifacts:
    return load_pipeline_artifacts()


def _write_csv(
    path: Path, art: PipelineArtifacts, rows: list[dict[str, object]], labels: list[str]
) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh, fieldnames=["test_row_index", *art.raw_columns, "Attack_Label"]
        )
        w.writeheader()
        for i, (r, lab) in enumerate(zip(rows, labels, strict=True)):
            w.writerow(
                {
                    "test_row_index": i,
                    **{c: r[c] for c in art.raw_columns},
                    "Attack_Label": lab,
                }
            )


def test_loader_two_formats_seeded_and_skips_fractional(
    art: PipelineArtifacts, tmp_path: Path
) -> None:
    df = pd.read_csv(art.root / "golden_test_raw.csv").head(12)
    rows = df.to_dict("records")
    rows[3]["SRC_TO_DST_SECOND_BYTES"] = "inf"  # inf tertulis "inf" harus diterima
    rows[5]["IN_BYTES"] = 7.5  # pecahan di kolom int -> dilewati
    by_name, by_index = tmp_path / "names.csv", tmp_path / "index.csv"
    _write_csv(
        by_name, art, rows, [art.class_names[int(v)] for v in df["Attack_Label"]]
    )  # sampel test set
    _write_csv(
        by_index, art, rows, [str(v) for v in df["Attack_Label"]]
    )  # format golden (indeks)

    a, b, c = (
        load_replay(by_name, art, 42),
        load_replay(by_index, art, 42),
        load_replay(by_name, art, 7),
    )
    assert a.skipped == 1 and len(a.rows) == 11
    assert a.labels == b.labels
    assert [r["test_row_index"] for r in a.rows] == [
        r["test_row_index"] for r in b.rows
    ]
    assert [r["test_row_index"] for r in a.rows] != [
        r["test_row_index"] for r in c.rows
    ]  # seed berbeda
    assert sum(a.class_distribution.values()) == 11 and set(a.labels) <= set(
        art.class_names
    )


def test_path_prefers_sample_else_warns_fallback(
    art: PipelineArtifacts,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = Settings(secret_key="x" * 40, replay_csv="")
    monkeypatch.setattr(replay_source, "SAMPLE_CSV", tmp_path / "missing.csv")
    with caplog.at_level(logging.WARNING, logger="idsylox.replay"):
        path, fallback = resolve_replay_path(settings, art)
    assert (
        fallback
        and path.name == "golden_test_raw.csv"
        and "REPLAY FALLBACK" in caplog.text
    )

    sample = tmp_path / "replay_test_sample.csv"
    sample.write_text("x", encoding="utf-8")
    monkeypatch.setattr(replay_source, "SAMPLE_CSV", sample)
    assert resolve_replay_path(settings, art) == (sample, False)
