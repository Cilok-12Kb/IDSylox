"""Template fallback yang mengikuti intent (bukan format "Incident Report").

Prinsip: tanpa LLM kita hanya menyajikan FAKTA dari konteks (metrik kelas asli, probabilitas, peringatan),
tidak mengarang IOC, dan pada replay/mock IP sumber adalah "display IP", bukan IOC, tanpa perintah blokir IP.
Format "Incident Report" tetap hanya untuk endpoint laporan (`app/mocks/assistant.full_report`).
"""

from __future__ import annotations

from typing import Any

from app.llm.context import build_alert_context
from app.llm.prompts import INTENTS

Json = dict[str, Any]
LAB = "[lab environment]"
# Bahasa yang sudah punya set template sendiri (B4.6 menambah "id"); selain itu jatuh ke en.
TEMPLATE_LANGS: dict[str, str] = {"en": "en", "id": "en"}
SMALL_SUPPORT = 100


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def _synthetic(ctx: Json) -> bool:
    return bool(ctx.get("displayFieldsSynthetic"))


def _ip_phrase(ctx: Json) -> str:
    ip = (ctx.get("flow") or {}).get("srcIp", "?")
    return (
        f"display IP `{ip}` (replay, not evidence)"
        if _synthetic(ctx)
        else f"source `{ip}`"
    )


def _class_facts(ctx: Json) -> list[str]:
    pred, perf = ctx["prediction"], ctx.get("modelPerformanceForPredictedClass") or {}
    out = [
        f"Predicted **{pred['class']}** with confidence {_pct(pred['confidence'])} (severity {ctx['alert']['severity']})."
    ]
    if pred.get("top3"):
        out.append(
            "Top probabilities: "
            + ", ".join(f"{t['class']} {_pct(t['p'])}" for t in pred["top3"])
            + "."
        )
    if perf:
        line = (
            f"Test-set metrics for {perf['class']}: precision {perf['precision']:.2f}, recall {perf['recall']:.2f}, "
            f"F1 {perf['f1']:.2f}, PR-AUC {perf['prAuc']:.2f}"
        )
        if perf.get("mostConfusedWith"):
            line += f"; most often confused with {perf['mostConfusedWith']}"
        out.append(line + ".")
        if perf["support"] < SMALL_SUPPORT:
            out.append(
                f"Only {perf['support']} test samples exist for this class, so its metrics are unstable."
            )
        if perf["precision"] < 0.5 or perf["recall"] < 0.5 or pred["confidence"] < 0.7:
            out.append("This prediction should be treated as unreliable.")
    if ctx.get("pipelineWarnings"):
        out.append(
            "Pipeline warnings: input was incomplete or contained unknown values, so the prediction is "
            "even less certain."
        )
    return out


def _caveat(ctx: Json) -> str:
    parts = ["The model can be wrong; this is a template answer without AI analysis."]
    if _synthetic(ctx):
        parts.append(
            "The IP addresses and timestamps are display values assigned by IDSylox replay, not observed "
            "evidence."
        )
    return " ".join(parts)


def _ttl_note(ctx: Json) -> str | None:
    note = (ctx.get("knownModelLimitations") or {}).get("note")
    tops = [
        c["feature"]
        for c in ((ctx.get("heuristicContributions") or {}).get("topNumeric") or [])
    ]
    return note if note and any("TTL" in f for f in tops) else None


def _verify_steps(ctx: Json) -> list[str]:
    dst = (ctx.get("flow") or {}).get("dstIp", "192.168.56.102")
    port = (ctx.get("flow") or {}).get("dstPort")
    steps = [
        f'{LAB} On the target ({dst}), review recent logs: `sudo journalctl --since "-30min" | tail -n 100`.',
        f"{LAB} Check listening services: `sudo ss -tulpn`"
        + (f" (focus on port {port})." if port else "."),
    ]
    if not _synthetic(ctx):
        steps.append(
            f"{LAB} Review connections from {_ip_phrase(ctx)}: `sudo ss -tn | grep {ctx['flow']['srcIp']}`."
        )
    return steps


def explain(ctx: Json) -> str:
    lines = [
        "## Summary",
        *_class_facts(ctx)[:2],
        "",
        "## Confidence & caveats",
        *_class_facts(ctx)[2:],
    ]
    ttl = _ttl_note(ctx)
    if ttl:
        lines += [ttl]
    lines += [_caveat(ctx)]
    return "\n".join(lines)


def mitigate(ctx: Json) -> str:
    steps = _verify_steps(ctx)
    lines = ["## Recommended actions"]
    lines += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    if not _synthetic(ctx):
        lines.append(
            f"{len(steps) + 1}. {LAB} If the analyst confirms malicious activity, consider a temporary "
            f"firewall rule for {_ip_phrase(ctx)} after approval."
        )
    verify = (
        "Compare the log findings with the alert time and the predicted class; "
        "look for other flows from the same source before acting."
    )
    lines += ["", "## How to verify", verify, "", _caveat(ctx)]
    return "\n".join(lines)


def false_positive(ctx: Json) -> str:
    facts = _class_facts(ctx)
    lines = [
        "## Assessment",
        "**Uncertain** — a template cannot decide between true and false positive.",
        *facts,
        "",
        "## What would confirm it",
    ]
    lines += [f"- {s}" for s in _verify_steps(ctx)]
    lines += [
        "- Check whether the flow matches known lab activity (a scan or test you started).",
        "",
        _caveat(ctx),
    ]
    return "\n".join(lines)


def free(ctx: Json | None, alert_id: str | None) -> str:
    if ctx is None:
        return "No alert is selected. Open an alert and use a quick action for context.\n\n_(template answer)_"
    return "\n".join(
        [
            "Template answer (AI unavailable) for the selected alert:",
            *_class_facts(ctx),
            "",
            _caveat(ctx),
        ]
    )


def template_answer(
    store: Any,
    alert_id: str | None,
    intent: str,
    pipeline: Any = None,
    ctx: Json | None = None,
    lang: str = "en",
) -> str:
    """Jawaban template untuk chat, mengikuti intent. `ctx` bisa diberikan agar tidak dibangun ulang.

    `lang` memilih set template (en | id). Template berbahasa Indonesia dipindah ke app/i18n pada B4.6;
    sampai saat itu semua bahasa memakai template en."""
    lang = TEMPLATE_LANGS.get(lang, "en")
    if ctx is None and alert_id:
        ctx = build_alert_context(store, alert_id, pipeline)
    if ctx is None:
        return free(None, alert_id)
    if intent not in INTENTS:
        intent = "free"
    return {
        "explain": explain,
        "mitigate": mitigate,
        "false_positive": false_positive,
    }.get(intent, lambda c: free(c, alert_id))(ctx)
