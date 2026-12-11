"""Kamus i18n server (Bahasa Indonesia) — kunci HARUS sama dengan en_text.py (diuji)."""

from __future__ import annotations

TEXT: dict[str, str] = {
    "tl_alert": "IDSylox membuat alert {alert}: prediksi {cls} (confidence {conf}, severity {sev}){note}",
    "tl_alert_note": " (timestamp tampilan replay, bukan hasil pengamatan)",
    "tl_flow_start": "Flow dimulai",
    "tl_flow_end": "Flow berakhir",
    "tl_status": "Status alert saat laporan dibuat: {status}",
    "tl_ai": "Laporan dibuat dengan bantuan AI; menunggu tinjauan analis",
    "tl_template": "Laporan template dibuat (AI tidak tersedia: {reason}); menunggu tinjauan analis",
    "title_default": "{cls} terdeteksi terhadap target lab",
    "title_low": "Kemungkinan aktivitas {cls} (confidence rendah)",
    "tpl_summary": "Model mengklasifikasikan flow ini sebagai {cls} dengan confidence {conf}. Ini petunjuk untuk analis, "
    "bukan serangan yang terkonfirmasi. Analisis AI tidak tersedia, sehingga laporan ini hanya mengulang fakta terverifikasi.",
    "tpl_ev_prediction": "Model memprediksi {cls} dengan confidence {conf}; probabilitas teratas: {top}.",
    "tpl_ev_metrics": "Metrik test set untuk {cls}: presisi {precision}, recall {recall}, F1 {f1}, PR-AUC {prauc}, "
    "support {support}.",
    "tpl_ev_heuristic": "Fitur heuristik (bukan penjelasan model): {features}.",
    "tpl_ev_warning": "{n} peringatan pipeline: input tidak lengkap atau tidak dikenal.",
    "tpl_act_logs": 'Tinjau log terbaru di target: `sudo journalctl --since "-30min" | tail -n 100`.',
    "tpl_act_logs_why": "Cari aktivitas di target sekitar waktu alert.",
    "tpl_act_ports": "Periksa layanan yang mendengarkan di target: `sudo ss -tulpn`.",
    "tpl_act_ports_why": "Pastikan hanya layanan yang diharapkan yang terbuka.",
    "tpl_act_compare": "Bandingkan dengan alert lain berkelas prediksi sama pada periode ini.",
    "tpl_act_compare_why": "Satu flow saja bukti yang lemah; cari pola di antara alert.",
    "tpl_act_sensor": "Tinjau koneksi yang melibatkan alamat sumber: `sudo ss -tn | grep {ip}`.",
    "tpl_act_sensor_why": "Alamat ini berasal dari sensor langsung, sehingga bisa diperiksa di target.",
    "tpl_limits": "Metrik kelas berasal dari test set dan bisa tidak stabil untuk kelas kecil. Fitur berbasis TTL bergantung "
    "pada testbed dataset. IP tampilan dan timestamp bukan bukti.",
    "tpl_limits_sensor": "Metrik kelas berasal dari test set dan bisa tidak stabil untuk kelas kecil. Fitur berbasis TTL "
    "bergantung pada testbed dataset.",
    "lang_instruction": "Tulis SEMUA bidang teks laporan dalam Bahasa Indonesia. Tulis desimal dengan TITIK (0.43), bukan koma. Tulis ribuan dengan spasi atau tanpa pemisah (135 622 atau 135622), jangan koma.",
    "reason_disabled": "AI dimatikan",
    "reason_not_configured": "AI belum dikonfigurasi",
    "reason_local_unavailable": "AI lokal tidak berjalan",
    "reason_model_missing": "model lokal belum terpasang",
    "reason_busy": "AI lokal sedang sibuk",
    "reason_timeout": "AI kehabisan waktu",
    "reason_quota": "kuota AI habis",
    "reason_upstream_error": "layanan AI bermasalah",
    "reason_auth_error": "kredensial AI ditolak",
    "reason_blocked": "respons AI diblokir atau kosong",
    "reason_invalid_output": "AI mengembalikan laporan tidak valid",
    "reason_unknown": "alasan tidak diketahui",
}
