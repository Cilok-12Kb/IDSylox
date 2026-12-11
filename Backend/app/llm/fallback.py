"""Template fallback chat yang mengikuti intent dan bahasa (en | id). Logika murni: SEMUA teks ada di app/i18n.

Prinsip: tanpa LLM kita hanya menyajikan FAKTA dari konteks (metrik kelas asli, probabilitas, peringatan), tidak
mengarang IOC, dan pada replay/mock IP sumber adalah "display IP" (bukan IOC), tanpa perintah blokir IP. Tidak ada
ground truth (konteks dibangun dari whitelist). Angka disisipkan dengan i18n.num(): desimal titik di KEDUA bahasa.
Format "Incident Report" tetap hanya untuk endpoint laporan (`app/mocks/assistant.full_report`).
"""

from __future__ import annotations

from typing import Any

from app.i18n import norm_lang, num, t
from app.llm.context import build_alert_context
from app.llm.prompts import INTENTS

Json = dict[str, Any]
LAB = "[lab environment]"
SMALL_SUPPORT = 100
# Alasan fallback yang punya teks ringkas di kamus (reason_*); selain itu -> reason_unknown.
KNOWN_REASONS = (
    "disabled",
    "not_configured",
    "local_unavailable",
    "model_missing",
    "busy",
    "timeout",
    "quota",
    "upstream_error",
    "auth_error",
    "blocked",
    "invalid_output",
)


def _pct(x: float | None, lang: str) -> str:
    """Persentase 1 desimal dengan TITIK di kedua bahasa (93.0%)."""
    return "n/a" if x is None else f"{num(x * 100, lang, 1)}%"


def _synthetic(ctx: Json) -> bool:
    return bool(ctx.get("displayFieldsSynthetic"))


def _ip_phrase(ctx: Json, lang: str) -> str:
    ip = (ctx.get("flow") or {}).get("srcIp", "?")
    return t(lang, "chat_ip_display" if _synthetic(ctx) else "chat_ip_source", ip=ip)


def reason_text(reason: str | None, lang: str, daily_budget: bool = False) -> str:
    """Alasan ringkas dari kamus. quota + budget harian -> kalimat khusus. Tidak memuat teks upstream."""
    if reason == "quota" and daily_budget:
        return t(lang, "reason_daily_budget")
    key = f"reason_{reason}" if reason in KNOWN_REASONS else "reason_unknown"
    return t(lang, key)


def _class_facts(ctx: Json, lang: str) -> list[str]:
    pred, perf = ctx["prediction"], ctx.get("modelPerformanceForPredictedClass") or {}
    out = [
        t(
            lang,
            "chat_predicted",
            cls=pred["class"],
            conf=_pct(pred["confidence"], lang),
            sev=ctx["alert"]["severity"],
        )
    ]
    if pred.get("top3"):
        items = ", ".join(f"{x['class']} {_pct(x['p'], lang)}" for x in pred["top3"])
        out.append(t(lang, "chat_top", items=items))
    if perf:
        line = t(
            lang,
            "chat_metrics",
            cls=perf["class"],
            precision=num(perf["precision"], lang),
            recall=num(perf["recall"], lang),
            f1=num(perf["f1"], lang),
            prauc=num(perf["prAuc"], lang),
        )
        if perf.get("mostConfusedWith"):
            line += t(lang, "chat_confused", other=perf["mostConfusedWith"])
        out.append(line + ".")
        if perf["support"] < SMALL_SUPPORT:
            out.append(t(lang, "chat_support", n=perf["support"]))
        if perf["precision"] < 0.5 or perf["recall"] < 0.5 or pred["confidence"] < 0.7:
            out.append(t(lang, "chat_unreliable"))
    if ctx.get("pipelineWarnings"):
        out.append(t(lang, "chat_pipeline_warn"))
    return out


def _caveat(ctx: Json, lang: str) -> str:
    parts = [t(lang, "chat_caveat")]
    if _synthetic(ctx):
        parts.append(t(lang, "chat_caveat_synth"))
    return " ".join(parts)


def _ttl_note(ctx: Json, lang: str) -> str | None:
    note = (ctx.get("knownModelLimitations") or {}).get("note")
    tops = [
        c["feature"]
        for c in ((ctx.get("heuristicContributions") or {}).get("topNumeric") or [])
    ]
    return t(lang, "chat_ttl") if note and any("TTL" in f for f in tops) else None


def _verify_steps(ctx: Json, lang: str) -> list[str]:
    flow = ctx.get("flow") or {}
    dst, port = flow.get("dstIp", "192.168.56.102"), flow.get("dstPort")
    steps = [
        t(lang, "chat_step_logs", lab=LAB, dst=dst),
        t(lang, "chat_step_ports_port", lab=LAB, port=port)
        if port
        else t(lang, "chat_step_ports", lab=LAB),
    ]
    if not _synthetic(
        ctx
    ):  # replay/mock: IP tampilan bukan bukti -> tanpa langkah berbasis IP sumber
        steps.append(
            t(
                lang,
                "chat_step_conn",
                lab=LAB,
                ip_phrase=_ip_phrase(ctx, lang),
                ip=flow["srcIp"],
            )
        )
    return steps


def explain(ctx: Json, lang: str = "en") -> str:
    facts = _class_facts(ctx, lang)
    lines = [
        t(lang, "chat_h_summary"),
        *facts[:2],
        "",
        t(lang, "chat_h_caveats"),
        *facts[2:],
    ]
    ttl = _ttl_note(ctx, lang)
    if ttl:
        lines += [ttl]
    lines += [_caveat(ctx, lang)]
    return "\n".join(lines)


def mitigate(ctx: Json, lang: str = "en") -> str:
    steps = _verify_steps(ctx, lang)
    lines = [t(lang, "chat_h_actions")]
    lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    if not _synthetic(ctx):
        lines.append(
            f"{len(steps) + 1}. "
            + t(lang, "chat_step_fw", lab=LAB, ip_phrase=_ip_phrase(ctx, lang))
        )
    lines += [
        "",
        t(lang, "chat_h_verify"),
        t(lang, "chat_verify"),
        "",
        _caveat(ctx, lang),
    ]
    return "\n".join(lines)


def false_positive(ctx: Json, lang: str = "en") -> str:
    lines = [
        t(lang, "chat_h_assess"),
        t(lang, "chat_uncertain"),
        *_class_facts(ctx, lang),
        "",
        t(lang, "chat_h_confirm"),
    ]
    lines += [f"- {s}" for s in _verify_steps(ctx, lang)]
    lines += [f"- {t(lang, 'chat_confirm_known')}", "", _caveat(ctx, lang)]
    return "\n".join(lines)


def free(ctx: Json | None, lang: str = "en") -> str:
    if ctx is None:
        return t(lang, "chat_no_alert")
    return "\n".join(
        [t(lang, "chat_free_intro"), *_class_facts(ctx, lang), "", _caveat(ctx, lang)]
    )


def template_answer(
    store: Any,
    alert_id: str | None,
    intent: str,
    pipeline: Any = None,
    ctx: Json | None = None,
    lang: str = "en",
    reason: str | None = None,
    daily_budget: bool = False,
) -> str:
    """Jawaban template untuk chat, mengikuti intent dan bahasa. `ctx` bisa diberikan agar tidak dibangun ulang.

    `reason` (opsional) menambah satu baris pembuka berisi alasan ringkas dari kamus. Tidak ada teks upstream.
    """
    lang = norm_lang(lang)
    if ctx is None and alert_id:
        ctx = build_alert_context(store, alert_id, pipeline)
    if intent not in INTENTS:
        intent = "free"
    builders = {
        "explain": explain,
        "mitigate": mitigate,
        "false_positive": false_positive,
    }
    if ctx is None:
        text = free(None, lang)
    elif intent in builders:
        text = builders[intent](ctx, lang)
    else:
        text = free(ctx, lang)
    if reason is not None:
        notice = t(lang, "chat_notice", reason=reason_text(reason, lang, daily_budget))
        return f"{notice}\n\n{text}"
    return text
