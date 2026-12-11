"""Kamus i18n (Indonesia): template fallback chat (llm/fallback.py). Kunci dan placeholder sama persis dengan en_chat."""

from __future__ import annotations

CHAT: dict[str, str] = {
    "reason_daily_budget": "anggaran permintaan AI harian sudah habis",
    "chat_notice": "> AI tidak tersedia: {reason}.",
    # judul bagian
    "chat_h_summary": "## Ringkasan",
    "chat_h_caveats": "## Keyakinan & catatan",
    "chat_h_actions": "## Tindakan yang disarankan",
    "chat_h_verify": "## Cara memverifikasi",
    "chat_h_assess": "## Penilaian",
    "chat_h_confirm": "## Yang dapat mengonfirmasi",
    # fakta kelas
    "chat_predicted": "Diprediksi **{cls}** dengan confidence {conf} (severity {sev}).",
    "chat_top": "Probabilitas teratas: {items}.",
    "chat_metrics": "Metrik test set untuk {cls}: presisi {precision}, recall {recall}, F1 {f1}, PR-AUC {prauc}",
    "chat_confused": "; paling sering tertukar dengan {other}",
    "chat_support": "Hanya ada {n} sampel test untuk kelas ini, sehingga metriknya tidak stabil.",
    "chat_unreliable": "Prediksi ini sebaiknya dianggap tidak andal.",
    "chat_pipeline_warn": "Peringatan pipeline: input tidak lengkap atau berisi nilai yang tidak dikenal, "
    "sehingga prediksi makin tidak pasti.",
    "chat_ttl": "Fitur dengan gain teratas pada model ini berbasis TTL. Nilai TTL sangat dipengaruhi konfigurasi "
    "testbed dataset dan belum tentu berlaku di jaringan lain, sehingga TTL saja adalah bukti yang lemah.",
    # catatan
    "chat_caveat": "Model bisa salah; ini jawaban template tanpa analisis AI.",
    "chat_caveat_synth": "Alamat IP dan timestamp adalah nilai tampilan yang ditetapkan oleh replay IDSylox, "
    "bukan bukti yang teramati.",
    "chat_ip_display": "IP tampilan `{ip}` (replay, bukan bukti)",
    "chat_ip_source": "sumber `{ip}`",
    # langkah verifikasi (perintah tetap dalam bahasa Inggris/shell)
    "chat_step_logs": '{lab} Pada target ({dst}), tinjau log terbaru: `sudo journalctl --since "-30min" | '
    "tail -n 100`.",
    "chat_step_ports": "{lab} Periksa layanan yang sedang mendengarkan: `sudo ss -tulpn`.",
    "chat_step_ports_port": "{lab} Periksa layanan yang sedang mendengarkan: `sudo ss -tulpn` "
    "(fokus pada port {port}).",
    "chat_step_conn": "{lab} Tinjau koneksi dari {ip_phrase}: `sudo ss -tn | grep {ip}`.",
    "chat_step_fw": "{lab} Bila analis memastikan ada aktivitas berbahaya, pertimbangkan aturan firewall "
    "sementara untuk {ip_phrase} setelah disetujui.",
    "chat_verify": "Bandingkan temuan di log dengan waktu alert dan kelas prediksi; cari flow lain dari "
    "sumber yang sama sebelum bertindak.",
    "chat_uncertain": "**Tidak pasti** — template tidak dapat memutuskan antara true positive dan false "
    "positive.",
    "chat_confirm_known": "Periksa apakah flow ini cocok dengan aktivitas lab yang Anda kenal (pemindaian "
    "atau uji yang Anda jalankan).",
    # free / tanpa alert
    "chat_free_intro": "Jawaban template (AI tidak tersedia) untuk alert yang dipilih:",
    "chat_no_alert": "Belum ada alert yang dipilih. Buka sebuah alert dan pakai aksi cepat untuk memberi "
    "konteks.\n\n_(jawaban template)_",
}
