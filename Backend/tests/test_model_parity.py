"""Uji paritas model: backend Windows CPU float32 vs dua acuan.

Otomatis dilewati bila TensorFlow tidak terpasang (requirements-ml.txt). Jika model gagal dimuat
atau paritas gagal, test GAGAL: jangan mengganti versi TF/Keras atau mengubah model.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # sebelum TensorFlow diimpor

import numpy as np
import pytest

pytest.importorskip("tensorflow", reason="requirements-ml.txt belum dipasang")

from app.core.config import get_settings
from app.ml import model_check as mc

ROOT = get_settings().artifact_path
CFG = json.loads((ROOT / "model_config.json").read_text(encoding="utf-8"))
CPU_REFERENCE = Path(__file__).parent / "fixtures" / "golden_probs_cpu_reference.npy"


def _backend_probs() -> tuple[np.ndarray, np.lib.npyio.NpzFile]:
    golden = np.load(ROOT / "golden_expected_predictions.npz", allow_pickle=False)
    model = mc.load_model(ROOT, CFG["model_file"])
    x = mc.preprocess_images(golden["images_uint8"])
    return mc.softmax(np.asarray(model.predict(x, batch_size=64, verbose=0))), golden


@pytest.fixture(scope="module")
def backend() -> tuple[np.ndarray, np.lib.npyio.NpzFile]:
    return _backend_probs()


def test_manifest_sha256_matches() -> None:
    assert mc.verify_manifest(ROOT) == []


def test_versions_match_training() -> None:
    rows = {
        name: same
        for name, _a, _e, same in mc.compare_versions(
            mc.runtime_versions(), CFG["versions"]
        )
    }
    assert rows["tensorflow"] and rows["keras"] and rows["numpy"]


def test_shapes_and_params() -> None:
    model = mc.load_model(ROOT, CFG["model_file"])
    assert list(model.input_shape[1:]) == CFG["input_shape"]
    assert list(model.output_shape[1:]) == [len(CFG["class_names"])]
    assert model.count_params() == CFG["architecture"]["n_params"]


def test_parity_vs_cpu_reference(
    backend: tuple[np.ndarray, np.lib.npyio.NpzFile],
) -> None:
    """Backend (Windows CPU) vs acuan CPU Linux/WSL yang sama-sama float32 tanpa TF32.

    Sekaligus membuktikan paritas Windows CPU vs Linux CPU. Diukur: 1.542e-06 antara CPU dan GPU tanpa TF32.
    """
    probs, golden = backend
    ref = np.load(CPU_REFERENCE, allow_pickle=False)
    assert ref.shape == probs.shape == (196, 10)
    assert (probs.argmax(axis=1) == ref.argmax(axis=1)).all()
    assert (probs.argmax(axis=1) == golden["preds"]).all()
    max_diff = float(np.abs(probs - ref).max())
    print(f"\n[parity] max |backend - cpu_reference| = {max_diff:.3e}")
    assert max_diff < 1e-4, max_diff


def test_parity_vs_training_golden(
    backend: tuple[np.ndarray, np.lib.npyio.NpzFile],
) -> None:
    """Backend vs golden_expected_predictions.npz: argmax 100% sama, selisih < 1e-2.

    Toleransi longgar disengaja: golden dibuat dari model .keras float32 yang SAMA tetapi di GPU
    (RTX 4050) dengan TF32 aktif (default). Terverifikasi di WSL (TF 2.21.0, model & gambar sama):
      CPU vs golden(GPU)            : max diff 3.607e-03, argmax 100% sama
      GPU tanpa TF32 vs golden(GPU) : max diff 3.605e-03, argmax 100% sama
      CPU vs GPU tanpa TF32         : max diff 1.542e-06
    Jadi selisih ~3.6e-3 berasal dari TF32 saat golden dibuat, bukan dari backend.
    """
    probs, golden = backend
    assert (probs.argmax(axis=1) == golden["preds"]).all()
    max_diff = float(np.abs(probs - golden["probs"]).max())
    print(f"\n[parity] max |backend - golden(GPU, TF32)| = {max_diff:.3e}")
    assert max_diff < 1e-2, max_diff
