"""Laporan TEMPLATE terstruktur (tanpa LLM) + judul/timeline yang dibangun SERVER, dua bahasa dari kamus i18n.

Aturan: pada dataSource replay/mock TIDAK ada tindakan berbasis IP tampilan (bukan bukti); tindakan fokus pada
verifikasi di target dan perbandingan dengan alert ssekelas. Judul mengikuti keandalan (revisi E).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.i18n import STRINGS, integer, norm_lang, num, t
from app.llm.schemas import (
    EvidenceItem,
    IncidentReport,
    LLMReport,
    RecommendedAction,
    TimelineEntry,
)
from app.reports.reliability import build_reliability

Json = dict[str, Any]


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def report_title(cls: str, low_reliability: bool, lang: str) -> str:
    """Revisi E: judul mengikuti keandalan (confidence rendah / kelas lemah)."""
    return t(lang, "title_low" if low_reliability else "title_default", cls=cls)


def build_timeline_i18n(
    ctx: Json,
    alert: Json,
    lang: str,
    ai: bool,
    reason: str | None = None,
    now: datetime | None = None,
) -> list[TimelineEntry]:
    """Timeline dari data NYATA di server. AI: 'AI-assisted report generated...'; template: alasan fallback (revisi D)."""
    now = now or datetime.now(UTC)
    pred = ctx["prediction"]
    note = t(lang, "tl_alert_note") if ctx.get("displayFieldsSynthetic") else ""
    out = [
        TimelineEntry(
            time=str(alert["timestamp"]),
            event=t(
                lang,
                "tl_alert",
                alert=alert["id"],
                cls=pred["class"],
                conf=num(pred["confidence"], lang),
                sev=alert["severity"],
                note=note,
            ),
        )
    ]
    flow = ctx.get("flow") or {}
    if ctx.get("dataSource") == "sensor":
        for key, label in (("startedAt", "tl_flow_start"), ("endedAt", "tl_flow_end")):
            if flow.get(key):
                out.append(TimelineEntry(time=str(flow[key]), event=t(lang, label)))
    status = alert.get("status", "unknown")
    status_text = STRINGS[norm_lang(lang)].get(f"st_{status}", status)
    out.append(
        TimelineEntry(time=_iso(now), event=t(lang, "tl_status", status=status_text))
    )
    why = STRINGS[norm_lang(lang)].get(f"reason_{reason}", t(lang, "reason_unknown"))
    last = t(lang, "tl_ai") if ai else t(lang, "tl_template", reason=why)
    out.append(TimelineEntry(time=_iso(now), event=last))
    return out


def limitations_text(ctx: Json, lang: str) -> str:
    return t(
        lang, "tpl_limits" if ctx.get("displayFieldsSynthetic") else "tpl_limits_sensor"
    )


def build_template_report(
    ctx: Json, alert: Json, lang: str, reason: str | None
) -> IncidentReport:
    """Laporan template: fakta terverifikasi saja. Tidak mengarang IOC; tidak ada tindakan berbasis IP tampilan."""
    pred, rel = ctx["prediction"], build_reliability(ctx)
    perf = ctx.get("modelPerformanceForPredictedClass") or {}
    top = (
        ", ".join(
            f"{p['class']} {num(p['p'] * 100, lang, 1)}%"
            for p in (pred.get("top3") or [])
        )
        or pred["class"]
    )
    heur = [
        h["feature"]
        for h in ((ctx.get("heuristicContributions") or {}).get("topNumeric") or [])[:5]
    ]
    evidence = [
        EvidenceItem(
            source="prediction",
            description=t(
                lang,
                "tpl_ev_prediction",
                cls=pred["class"],
                conf=num(pred["confidence"], lang),
                top=top,
            ),
        )
    ]
    if perf:
        evidence.append(
            EvidenceItem(
                source="model_metrics",
                description=t(
                    lang,
                    "tpl_ev_metrics",
                    cls=pred["class"],
                    precision=num(perf["precision"], lang),
                    recall=num(perf["recall"], lang),
                    f1=num(perf["f1"], lang),
                    prauc=num(perf["prAuc"], lang),
                    support=integer(perf["support"], lang),
                ),
            )
        )
    if heur:
        evidence.append(
            EvidenceItem(
                source="heuristic",
                description=t(lang, "tpl_ev_heuristic", features=", ".join(heur)),
            )
        )
    if ctx.get("pipelineWarnings"):
        evidence.append(
            EvidenceItem(
                source="pipeline_warning",
                description=t(lang, "tpl_ev_warning", n=len(ctx["pipelineWarnings"])),
            )
        )
    steps = [("tpl_act_logs", True), ("tpl_act_ports", True)]
    actions = [
        RecommendedAction(
            order=i,
            action=t(lang, k),
            labEnvironment=lab,
            rationale=t(lang, f"{k}_why"),
        )
        for i, (k, lab) in enumerate(steps, 1)
    ]
    if (
        ctx.get("dataSource") == "sensor"
    ):  # sumber nyata: alamat sumber boleh diperiksa di target
        ip = (ctx.get("flow") or {}).get("srcIp", "")
        actions.append(
            RecommendedAction(
                order=3,
                action=t(lang, "tpl_act_sensor", ip=ip),
                labEnvironment=True,
                rationale=t(lang, "tpl_act_sensor_why"),
            )
        )
    else:  # replay/mock: JANGAN ada tindakan berbasis IP tampilan
        actions.append(
            RecommendedAction(
                order=3,
                action=t(lang, "tpl_act_compare"),
                labEnvironment=False,
                rationale=t(lang, "tpl_act_compare_why"),
            )
        )
    llm = LLMReport(
        title=report_title(pred["class"], bool(rel["lowReliability"]), lang),
        summary=t(
            lang, "tpl_summary", cls=pred["class"], conf=num(pred["confidence"], lang)
        ),
        affectedHosts=[h for h in {(ctx.get("flow") or {}).get("dstIp", "")} if h],
        evidence=evidence,
        recommendedActions=actions,
        modelLimitations=limitations_text(ctx, lang),
    )
    return IncidentReport(
        **llm.model_dump(),
        severity=alert["severity"],
        timeline=build_timeline_i18n(ctx, alert, lang, ai=False, reason=reason),
        analystNotes="",
    )
