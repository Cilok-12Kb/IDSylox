"""Verifikasi artefak model & uji paritas (BELUM dipakai untuk prediksi live; itu Fase B2).

CUDA dimatikan SEBELUM TensorFlow diimpor: inferensi hanya di CPU.
Tidak mengubah file model/artefak apa pun; semua akses read-only.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

PARITY_PROB_TARGET = 1e-4


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def runtime_versions() -> dict[str, str]:
    import h5py
    import keras
    import numpy
    import tensorflow

    return {
        "python": platform.python_version(),
        "tensorflow": tensorflow.__version__,
        "keras": keras.__version__,
        "numpy": numpy.__version__,
        "h5py": h5py.__version__,
    }


def compare_versions(
    actual: dict[str, str], expected: dict[str, str]
) -> list[tuple[str, str, str, bool]]:
    """(nama, runtime, training, sama?). Python hanya dibandingkan minor-nya (3.12.x)."""
    rows = []
    for k in ("python", "tensorflow", "keras", "numpy"):
        a, e = actual[k], expected.get(k, "?")
        same = a.rsplit(".", 1)[0] == e.rsplit(".", 1)[0] if k == "python" else a == e
        rows.append((k, a, e, same))
    rows.append(("h5py", actual["h5py"], "(tidak dicatat di model_config)", True))
    return rows


def verify_manifest(root: Path) -> list[tuple[str, str]]:
    """Kembalikan daftar (file, masalah). Kosong = semua cocok."""
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    problems: list[tuple[str, str]] = []
    for name, meta in manifest["files"].items():
        p = root / name
        if not p.is_file():
            problems.append((name, "hilang"))
        elif sha256_file(p) != meta["sha256"]:
            problems.append((name, "SHA-256 berbeda"))
    return problems


def load_model(root: Path, model_file: str) -> Any:
    import keras

    return keras.models.load_model(root / model_file, compile=False)


def preprocess_images(images_uint8: Any) -> Any:
    """PERSIS model_config['input_preprocessing']: float32 / 255.0 lalu (x - 0.5) / 0.5."""
    import numpy as np

    x = images_uint8.astype(np.float32) / np.float32(255.0)
    return ((x - np.float32(0.5)) / np.float32(0.5)).astype(np.float32)


def softmax(logits: Any) -> Any:
    import numpy as np

    z = logits.astype(np.float64)
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def parity(model: Any, root: Path) -> dict[str, Any]:
    """Bandingkan prediksi model dengan golden_expected_predictions.npz (float32 vs float32)."""
    import numpy as np

    g = np.load(root / "golden_expected_predictions.npz", allow_pickle=False)
    x = preprocess_images(g["images_uint8"])
    probs = softmax(np.asarray(model.predict(x, batch_size=64, verbose=0)))
    preds = probs.argmax(axis=1)
    diff = np.abs(probs - g["probs"])
    per_sample = diff.max(axis=1)
    worst = int(per_sample.argmax())
    one = softmax(
        np.concatenate(
            [np.asarray(model.predict_on_batch(x[k : k + 1])) for k in range(len(x))]
        )
    )
    return {
        "n_over_1e4": int((per_sample > 1e-4).sum()),
        "n_over_1e3": int((per_sample > 1e-3).sum()),
        "worst_sample": worst,
        "worst_class": int(diff[worst].argmax()),
        "worst_ours": float(probs[worst].max()),
        "worst_golden": float(g["probs"][worst].max()),
        "max_abs_diff_batch1": float(np.abs(one - g["probs"]).max()),
        "n": len(preds),
        "argmax_match": int((preds == g["preds"]).sum()),
        "argmax_agreement": float((preds == g["preds"]).mean()),
        "max_abs_diff": float(diff.max()),
        "mean_abs_diff": float(diff.mean()),
        "accuracy_vs_y_true": float((preds == g["y_true"]).mean()),
    }


def benchmark(
    model: Any, root: Path, warmup: int = 5, runs: int = 100
) -> dict[str, float]:
    """Waktu inferensi CPU (ms per panggilan) untuk batch 1 dan 64. Memakai model.predict_on_batch."""
    import numpy as np

    g = np.load(root / "golden_expected_predictions.npz", allow_pickle=False)
    x_all = preprocess_images(g["images_uint8"])
    out: dict[str, float] = {}
    for bs in (1, 64):
        x = x_all[np.arange(bs) % len(x_all)]
        for _ in range(warmup):
            model.predict_on_batch(x)
        t0 = time.perf_counter()
        for _ in range(runs):
            model.predict_on_batch(x)
        out[f"batch_{bs}_ms"] = (time.perf_counter() - t0) / runs * 1000
    return out


def python_executable() -> str:
    return sys.executable
