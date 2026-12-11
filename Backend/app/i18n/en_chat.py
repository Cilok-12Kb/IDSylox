"""Kamus i18n (English): template fallback chat (llm/fallback.py). Dipakai saat AI tidak tersedia.

Prinsip template: hanya FAKTA dari konteks; pada replay/mock IP adalah "display IP" (bukan bukti), tanpa saran
memblokir IP. Angka disisipkan dari kode lewat i18n.num()/integer() (desimal titik, ribuan spasi tipis U+202F).
`chat_ttl` HARUS sama dengan llm.context.TTL_LIMITATION (dijaga test).
"""

from __future__ import annotations

CHAT: dict[str, str] = {
    "reason_daily_budget": "the daily AI request budget is used up",
    "chat_notice": "> AI unavailable: {reason}.",
    # judul bagian
    "chat_h_summary": "## Summary",
    "chat_h_caveats": "## Confidence & caveats",
    "chat_h_actions": "## Recommended actions",
    "chat_h_verify": "## How to verify",
    "chat_h_assess": "## Assessment",
    "chat_h_confirm": "## What would confirm it",
    # fakta kelas
    "chat_predicted": "Predicted **{cls}** with confidence {conf} (severity {sev}).",
    "chat_top": "Top probabilities: {items}.",
    "chat_metrics": "Test-set metrics for {cls}: precision {precision}, recall {recall}, F1 {f1}, PR-AUC {prauc}",
    "chat_confused": "; most often confused with {other}",
    "chat_support": "Only {n} test samples exist for this class, so its metrics are unstable.",
    "chat_unreliable": "This prediction should be treated as unreliable.",
    "chat_pipeline_warn": "Pipeline warnings: input was incomplete or contained unknown values, so the "
    "prediction is even less certain.",
    "chat_ttl": "Top-gain features of this model are TTL-based. TTL values are strongly shaped by the "
    "dataset's testbed configuration and may not hold on other networks, so TTL alone is weak evidence.",
    # catatan
    "chat_caveat": "The model can be wrong; this is a template answer without AI analysis.",
    "chat_caveat_synth": "The IP addresses and timestamps are display values assigned by IDSylox replay, "
    "not observed evidence.",
    "chat_ip_display": "display IP `{ip}` (replay, not evidence)",
    "chat_ip_source": "source `{ip}`",
    # langkah verifikasi (perintah tetap dalam bahasa Inggris/shell)
    "chat_step_logs": '{lab} On the target ({dst}), review recent logs: `sudo journalctl --since "-30min" | '
    "tail -n 100`.",
    "chat_step_ports": "{lab} Check listening services: `sudo ss -tulpn`.",
    "chat_step_ports_port": "{lab} Check listening services: `sudo ss -tulpn` (focus on port {port}).",
    "chat_step_conn": "{lab} Review connections from {ip_phrase}: `sudo ss -tn | grep {ip}`.",
    "chat_step_fw": "{lab} If the analyst confirms malicious activity, consider a temporary firewall rule for "
    "{ip_phrase} after approval.",
    "chat_verify": "Compare the log findings with the alert time and the predicted class; look for other "
    "flows from the same source before acting.",
    "chat_uncertain": "**Uncertain** — a template cannot decide between true and false positive.",
    "chat_confirm_known": "Check whether the flow matches known lab activity (a scan or test you started).",
    # free / tanpa alert
    "chat_free_intro": "Template answer (AI unavailable) for the selected alert:",
    "chat_no_alert": "No alert is selected. Open an alert and use a quick action for context.\n\n"
    "_(template answer)_",
}
