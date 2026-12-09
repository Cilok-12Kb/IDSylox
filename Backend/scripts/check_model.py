"""Cek model & artefak, uji paritas, benchmark CPU. Menulis ../docs/MODEL_INFO.md.

Jalankan:  python scripts/check_model.py (dari folder Backend, dengan venv aktif)
Tidak mengubah file di models/. Jika load/paritas GAGAL: versi TF/Keras TIDAK diganti; error dicatat.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = (
    "-1"  # sebelum TensorFlow diimpor\nif hasattr(sys.stdout, "reconfigure"):\n    sys.stdout.reconfigure(encoding="utf-8")  # konsol Windows (cp1252) tidak bisa mencetak tanda panah
)

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.ml import model_check as mc

ROOT = BACKEND / os.environ.get("ARTIFACT_DIR", "models")
DOC = BACKEND.parent / "docs" / "MODEL_INFO.md"


def main() -> int:
    cfg = json.loads((ROOT / "model_config.json").read_text(encoding="utf-8"))
    lines: list[str] = []
    ok = True

    def out(s: str = "") -> None:
        print(s)
        lines.append(s)

    out("# MODEL_INFO — hasil verifikasi model & artefak")
    out(
        f"\nDibuat: {datetime.now().isoformat(timespec='seconds')} · Platform: {mc.platform.platform()} · CPU saja (CUDA_VISIBLE_DEVICES=-1)"
    )
    out("\nRepresentasi input: **adaptive-resolution flow-as-image** (36×36×3).")

    # 1. versi
    out("\n## 1. Versi")
    versions = mc.runtime_versions()
    rows = mc.compare_versions(versions, cfg["versions"])
    out("\n| Paket | Runtime ini | Training | Status |\n|---|---|---|---|")
    for name, a, e, same in rows:
        out(f"| {name} | {a} | {e} | {'sama' if same else '**BERBEDA**'} |")
    if not all(r[3] for r in rows):
        out("\n> Ada versi yang berbeda dari training (lihat tabel).")

    # 2. manifest
    out("\n## 2. Integritas artefak (SHA-256 vs manifest.json)")
    problems = mc.verify_manifest(ROOT)
    n_files = len(
        json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["files"]
    )
    if problems:
        ok = False
        out(f"\n**GAGAL** — {len(problems)} dari {n_files} file bermasalah:")
        for name, why in problems:
            out(f"- `{name}`: {why}")
    else:
        out(f"\nSemua {n_files} file cocok dengan manifest.json.")

    # 3-4. load + shape/param
    out("\n## 3. Load model (CPU, `compile=False`)")
    model = None
    try:
        model = mc.load_model(ROOT, cfg["model_file"])
        out(f"\nBerhasil memuat `{cfg['model_file']}`.")
    except Exception as exc:  # noqa: BLE001 - dicatat apa adanya, versi TF/Keras tidak diubah
        ok = False
        out(f"\n**GAGAL memuat model**: `{type(exc).__name__}: {exc}`")
        out("\n```\n" + traceback.format_exc() + "\n```")
        out(
            "\nTidak ada perubahan versi TF/Keras, file model, maupun arsitektur. Laporkan ke pemilik proyek."
        )

    if model is not None:
        out("\n## 4. Shape & parameter vs model_config.json")
        in_shape = list(model.input_shape[1:])
        out_shape = list(model.output_shape[1:])
        n_params = int(model.count_params())
        checks = [
            ("input shape", in_shape, list(cfg["input_shape"])),
            ("output (jumlah kelas)", out_shape, [len(cfg["class_names"])]),
            ("jumlah parameter", n_params, cfg["architecture"]["n_params"]),
        ]
        out("\n| Item | Model | model_config | Status |\n|---|---|---|---|")
        for name, a, e in checks:
            same = a == e
            ok &= same
            out(f"| {name} | {a} | {e} | {'sama' if same else '**BERBEDA**'} |")

        # 5. paritas
        out("\n## 5. Uji paritas")
        out(
            "\nPreprocessing: `float32 / 255.0` lalu `(x - 0.5) / 0.5`; prediksi -> softmax. Sama dengan `tests/test_model_parity.py`."
        )
        import numpy as np

        g = np.load(ROOT / "golden_expected_predictions.npz", allow_pickle=False)
        probs = mc.softmax(
            np.asarray(
                model.predict(
                    mc.preprocess_images(g["images_uint8"]), batch_size=64, verbose=0
                )
            )
        )
        ref = np.load(
            BACKEND / "tests" / "fixtures" / "golden_probs_cpu_reference.npy",
            allow_pickle=False,
        )
        d_ref = float(np.abs(probs - ref).max())
        d_gold = float(np.abs(probs - g["probs"]).max())
        a_ref = int((probs.argmax(1) == ref.argmax(1)).sum())
        a_gold = int((probs.argmax(1) == g["preds"]).sum())
        n = len(probs)
        ok1 = a_ref == n and d_ref < 1e-4
        ok2 = a_gold == n and d_gold < 1e-2
        ok &= ok1 and ok2
        out(
            "\n| Uji | Acuan | Argmax sama | max abs selisih | Batas | Status |\n|---|---|---|---|---|---|"
        )
        out(
            f"| 1. `test_parity_vs_cpu_reference` | `golden_probs_cpu_reference.npy` (CPU Linux/WSL, float32) | {a_ref}/{n} | {d_ref:.3e} | < 1e-4 | {'LULUS' if ok1 else '**GAGAL**'} |"
        )
        out(
            f"| 2. `test_parity_vs_training_golden` | `golden_expected_predictions.npz` (GPU, TF32) | {a_gold}/{n} | {d_gold:.3e} | < 1e-2 | {'LULUS' if ok2 else '**GAGAL**'} |"
        )
        out("\nUji 1 sekaligus membuktikan paritas Windows CPU vs Linux CPU.")
        out("\n### Penyebab selisih ~3.6e-3 terhadap golden: TF32 di GPU")
        out(
            "\n`golden_expected_predictions.npz` dibuat dari model `.keras` float32 yang SAMA, tetapi di GPU (RTX 4050) "
            "dengan TF32 aktif (default). Diverifikasi di WSL (TensorFlow 2.21.0, model dan gambar golden yang sama):"
        )
        out("\n| Perbandingan | max abs selisih | Argmax |\n|---|---|---|")
        out("| CPU vs golden (GPU) | 3.607e-03 | 100% sama |")
        out("| GPU tanpa TF32 vs golden (GPU) | 3.605e-03 | 100% sama |")
        out("| CPU vs GPU tanpa TF32 | 1.542e-06 | - |")
        out(
            "\nKesimpulan: selisih 3.6e-3 disebabkan TF32 saat golden dibuat, bukan bug backend. "
            f"(Untuk model_config.json: `max_abs_prob_diff` = {cfg['parity_check']['max_abs_prob_diff']:.3e} adalah "
            "perbandingan model training mixed-precision vs ekspor float32, hal terpisah.)"
        )
        out(
            f"\nAkurasi pada 196 sampel golden terhadap `y_true`: {float((probs.argmax(1) == g['y_true']).mean()):.2%} (informasi; sama dengan `accuracy_on_golden_infer_model`)."
        )

        # 6. benchmark
        out("\n## 6. Waktu inferensi CPU")
        b = mc.benchmark(model, ROOT)
        tb = cfg["inference_benchmark_training_device"]
        out("\nWarm-up 5×, rata-rata 100× (`predict_on_batch`, ms per panggilan).")
        out(
            "\n| Batch | Backend CPU (ms) | Per sampel (ms) | Perangkat training/GPU (ms) |\n|---|---|---|---|"
        )
        out(
            f"| 1 | {b['batch_1_ms']:.2f} | {b['batch_1_ms']:.2f} | {tb['batch_1_ms']} |"
        )
        out(
            f"| 64 | {b['batch_64_ms']:.2f} | {b['batch_64_ms'] / 64:.3f} | {tb['batch_64_ms']} |"
        )
        out(
            "\nAngka GPU berasal dari training dan **bukan** latensi server ini; B2 memakai pengukuran CPU di atas."
        )

    out("\n## Kesimpulan")
    out(
        "\n"
        + (
            "**SEMUA CEK LULUS.**"
            if ok
            else "**ADA CEK YANG GAGAL** — lihat bagian di atas."
        )
    )
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nDitulis ke {DOC}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
