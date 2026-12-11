"""Kamus i18n server (English) — teks isi yang dibangun SERVER: timeline, judul, template laporan & chat."""

from __future__ import annotations

TEXT: dict[str, str] = {
    # timeline (revisi D)
    "tl_alert": "IDSylox raised alert {alert}: predicted {cls} (confidence {conf}, severity {sev}){note}",
    "tl_alert_note": " (replay display timestamp, not observed)",
    "tl_flow_start": "Flow started",
    "tl_flow_end": "Flow ended",
    "tl_status": "Alert status at report time: {status}",
    "tl_ai": "AI-assisted report generated; pending analyst review",
    "tl_template": "Template report generated (AI unavailable: {reason}); pending analyst review",
    # judul (revisi E)
    "title_default": "{cls} flagged against the lab target",
    "title_low": "Possible {cls} activity (low confidence)",
    # laporan template
    "tpl_summary": "The model classified this flow as {cls} with confidence {conf}. This is a lead for the analyst, "
    "not a confirmed attack. No AI analysis was available, so this report only restates verified facts.",
    "tpl_ev_prediction": "The model predicted {cls} with confidence {conf}; top probabilities: {top}.",
    "tpl_ev_metrics": "Test-set metrics for {cls}: precision {precision}, recall {recall}, F1 {f1}, PR-AUC {prauc}, "
    "support {support}.",
    "tpl_ev_heuristic": "Heuristic features (not a model explanation): {features}.",
    "tpl_ev_warning": "{n} pipeline warning(s): input was incomplete or unknown.",
    "tpl_act_logs": 'Review recent logs on the target: `sudo journalctl --since "-30min" | tail -n 100`.',
    "tpl_act_logs_why": "Look for activity on the target around the alert time.",
    "tpl_act_ports": "Check listening services on the target: `sudo ss -tulpn`.",
    "tpl_act_ports_why": "Confirm that only expected services are exposed.",
    "tpl_act_compare": "Compare with other alerts of the same predicted class in this period.",
    "tpl_act_compare_why": "One flow alone is weak evidence; look for a pattern across alerts.",
    "tpl_act_sensor": "Review connections involving the source address: `sudo ss -tn | grep {ip}`.",
    "tpl_act_sensor_why": "The address comes from a live sensor, so it can be checked on the target.",
    "tpl_limits": "Class metrics come from the test set and can be unstable for small classes. TTL-based features depend on "
    "the dataset testbed. Display IP addresses and timestamps are not evidence.",
    "tpl_limits_sensor": "Class metrics come from the test set and can be unstable for small classes. TTL-based features "
    "depend on the dataset testbed.",
    "lang_instruction": "Write every text field of the report in English. Write decimals with a dot (0.43). Write thousands with a space or no separator (135 622 or 135622), never a comma.",
    "reason_disabled": "AI is turned off",
    "reason_not_configured": "AI is not configured",
    "reason_local_unavailable": "local AI is not running",
    "reason_model_missing": "local model not installed",
    "reason_busy": "local AI is busy",
    "reason_timeout": "AI timed out",
    "reason_quota": "AI quota reached",
    "reason_upstream_error": "AI service error",
    "reason_auth_error": "AI credentials rejected",
    "reason_blocked": "AI response blocked or empty",
    "reason_invalid_output": "AI returned an invalid report",
    "reason_unknown": "unknown reason",
}
