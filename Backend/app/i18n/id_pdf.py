"""Kamus i18n server (Bahasa Indonesia) — bagian PDF. Kunci HARUS sama dengan en_pdf.py (diuji)."""
from __future__ import annotations

PDF: dict[str, str] = {
    "title": "Laporan Insiden IDSylox", "incident": "Insiden", "version": "Versi", "created": "Dibuat",
    "provider": "Dibuat oleh", "badge_ai": "Dibuat AI — tinjau sebelum dipakai",
    "badge_template": "Template (AI tidak tersedia)", "alert": "Ringkasan alert", "predicted": "Kelas prediksi",
    "confidence": "Confidence", "severity": "Severity", "top3": "Probabilitas top-3", "flow": "Flow",
    "protocol": "Protokol", "traffic": "Trafik", "duration": "Durasi", "source": "Sumber data",
    "synthetic": "IP tampilan (replay, bukan bukti)", "image": "Citra flow adaptive-resolution (36×36)",
    "image_note": "Input model yang sebenarnya untuk alert ini, dirender dari 736 fiturnya (nearest-neighbour, tanpa smoothing).",
    "image_none": "Citra tidak tersedia (tidak ada vektor fitur untuk sumber data ini).",
    "img_important": "Zona penting: {grid}×{grid} blok {block}×{block} = {n} fitur "
                     "({px}×{px} px, penanda kurung di tepi atas dan kiri)",
    "img_regular": "Zona reguler: {n} fitur, 1 piksel per fitur", "img_padding": "Padding: {n} px (nilai 0)",
    "img_total": "Total: {n} fitur → {px} px · {cmap}", "img_bracket": "0–{px} px", "scale_value": "nilai",
    "reliability": "Keandalan model", "metrics": "Metrik kelas (test set)", "no_flags": "Tidak ada peringatan keandalan.",
    "th_class": "Kelas", "th_precision": "Presisi", "th_recall": "Recall", "th_f1": "F1", "th_prauc": "PR-AUC",
    "th_support": "Support",
    "summary": "Ringkasan", "evidence": "Bukti", "actions": "Tindakan yang disarankan",
    "verify": "Cara memverifikasi", "limitations": "Keterbatasan model", "timeline": "Linimasa",
    "notes": "Catatan analis", "evaluation": "Evaluasi (khusus replay)", "ground_truth": "Ground truth",
    "model_correct": "Model benar", "yes": "Ya", "no": "Tidak",
    "eval_note": "Bagian ini hanya ada untuk data replay. Ground truth tidak tersedia di dunia nyata dan tidak pernah dilihat LLM.",
    "hosts": "Host terdampak", "lab_tag": "[lab environment]", "none": "(tidak ada)",
    "approval": "Setiap langkah memerlukan persetujuan analis. Asisten tidak menjalankan aksi apa pun.",
    "footer": "IDSylox · Lingkungan lab — bukan untuk produksi", "page": "Halaman", "of": "dari",
    "utc": "UTC", "wib": "WIB",
    "dir_fwd": "sumber→tujuan", "dir_rev": "tujuan→sumber", "unit_bytes": "byte", "unit_pkts": "paket",
    "sev_critical": "KRITIS", "sev_high": "TINGGI", "sev_medium": "SEDANG", "sev_low": "RENDAH",
    "st_new": "baru", "st_investigating": "diselidiki", "st_resolved": "selesai", "st_false_positive": "false positive",
    "ev_prediction": "Prediksi", "ev_flow": "Flow", "ev_heuristic": "Heuristik",
    "ev_model_metrics": "Metrik model", "ev_pipeline_warning": "Peringatan pipeline",
}

FLAGS: dict[str, str] = {
    "low_confidence": "Confidence {confidence} di bawah 0.70; anggap prediksi ini tidak pasti.",
    "weak_class": "Presisi {precision} / recall {recall} untuk {cls} di bawah 0.50; kelas ini tidak andal.",
    "confused": "{cls} paling sering tertukar dengan {other}.",
    "small_support": "Hanya {support} sampel uji untuk {cls}; metriknya tidak stabil.",
    "pipeline_warnings": "{n} peringatan pipeline: input tidak lengkap/tidak dikenal, sehingga prediksi makin tidak pasti.",
    "ttl": "Fitur dengan gain teratas berbasis TTL; TTL bergantung pada testbed dataset dan bisa tidak berlaku di jaringan lain.",
    "synthetic": "IP dan timestamp adalah nilai tampilan (replay/mock), bukan bukti yang teramati.",
}
