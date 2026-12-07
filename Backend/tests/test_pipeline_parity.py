"""Paritas berlapis pipeline inferensi vs data emas hasil riset (196 flow golden_test_raw.csv).

Lapis 1 preprocess, lapis 2 citra, lapis 3 probabilitas. Toleransi TIDAK boleh dilonggarkan: bila gagal,
cari tahap pertama yang berbeda (pesan assert menyebut kolom/piksel dan nilainya).
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # sebelum TensorFlow diimpor

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

pytest.importorskip("tensorflow", reason="requirements-ml.txt belum dipasang")

from app.ml.artifacts import PipelineArtifacts, load_pipeline_artifacts  # noqa: E402
from app.ml.image import to_images  # noqa: E402
from app.ml.model import CnnModel  # noqa: E402
from app.ml.preprocess import preprocess  # noqa: E402

CPU_REFERENCE = Path(__file__).parent / "fixtures" / "golden_probs_cpu_reference.npy"


@pytest.fixture(scope="module")
def art() -> PipelineArtifacts:
    return load_pipeline_artifacts()


@pytest.fixture(scope="module")
def raw(art: PipelineArtifacts) -> pd.DataFrame:
    return pd.read_csv(art.root / "golden_test_raw.csv")


@pytest.fixture(scope="module")
def x(art: PipelineArtifacts, raw: pd.DataFrame) -> np.ndarray:
    out, warnings = preprocess(raw, art)
    assert not any(warnings), "golden tidak boleh menghasilkan warning"
    return out


@pytest.fixture(scope="module")
def images(art: PipelineArtifacts, x: np.ndarray) -> np.ndarray:
    return to_images(x, art)


def test_layer1_preprocess_matches_golden(art: PipelineArtifacts, raw: pd.DataFrame, x: np.ndarray) -> None:
    golden = np.load(art.root / "golden_test_transformed.npz", allow_pickle=True)
    assert list(golden["feature_order"]) == art.feature_order  # urutan kolom identik
    assert (golden["test_row_index"] == raw["test_row_index"].to_numpy()).all()
    assert x.dtype == np.float32 and x.shape == golden["X"].shape == (196, 736)
    diff = np.abs(x - golden["X"])
    if diff.max() >= 1e-6:
        r, c = np.unravel_index(diff.argmax(), diff.shape)
        pytest.fail(f"baris {r} kolom {art.feature_order[c]}: ours={x[r, c]!r} golden={golden['X'][r, c]!r}")
    print(f"\n[parity L1] preprocess max |diff| = {diff.max():.3e}")
    assert diff.max() == 0.0


def test_layer2_images_identical(art: PipelineArtifacts, images: np.ndarray) -> None:
    golden = np.load(art.root / "golden_test_images_uint8.npy", allow_pickle=False)
    assert images.dtype == np.uint8 and images.shape == golden.shape == (196, 36, 36, 3)
    n_diff = int((images != golden).sum())
    if n_diff:
        i, r, c, ch = np.argwhere(images != golden)[0]
        pytest.fail(f"{n_diff} nilai piksel beda; pertama: citra {i} piksel ({r},{c}) kanal {ch}: "
                    f"ours={images[i, r, c, ch]} golden={golden[i, r, c, ch]}")
    print(f"\n[parity L2] image pixels berbeda = {n_diff}")


def test_layer3_probabilities_match_cpu_reference(art: PipelineArtifacts, images: np.ndarray) -> None:
    probs = CnnModel(art).predict(images)
    ref = np.load(CPU_REFERENCE, allow_pickle=False)
    assert probs.shape == ref.shape == (196, 10)
    agree = float((probs.argmax(1) == ref.argmax(1)).mean())
    max_diff = float(np.abs(probs - ref).max())
    print(f"\n[parity L3] argmax agreement = {agree:.0%}, max |diff| = {max_diff:.3e}")
    assert agree == 1.0
    assert max_diff < 1e-4
    assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-6)
