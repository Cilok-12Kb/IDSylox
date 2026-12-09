"""Laporan insiden: structured output + validasi Pydantic + guard IP + timeline/severity dari SERVER."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from app.llm.base import LLMError, LLMProvider
from app.llm.context import allowed_ips
from app.llm.prompts import ChatTurn, report_system_prompt, report_turns
from app.llm.sanitizer import redact_ips
from app.llm.schemas import IncidentReport, LLMReport, TimelineEntry
from app.reports.reliability import build_reliability
from app.reports.template import build_timeline_i18n, report_title

logger = logging.getLogger("idsylox.llm.report")
Json = dict[str, Any]
REPORT_REQUEST = "Generate an incident report for the selected alert."


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_timeline(
    context: Json, alert: Json, now: datetime | None = None
) -> list[TimelineEntry]:
    """Timeline dari data NYATA di server: waktu alert, flow start/end (hanya sensor), status, waktu laporan."""
    now = now or datetime.now(UTC)
    pred = context["prediction"]
    synthetic = context.get("displayFieldsSynthetic", False)
    note = " (replay display timestamp, not observed)" if synthetic else ""
    out = [
        TimelineEntry(
            time=str(alert["timestamp"]),
            event=f"IDSylox raised alert {alert['id']}: predicted {pred['class']} "
            f"(confidence {pred['confidence']:.2f}, severity {alert['severity']}){note}",
        )
    ]
    flow = context.get("flow") or {}
    if context.get("dataSource") == "sensor":
        for key, label in (("startedAt", "Flow started"), ("endedAt", "Flow ended")):
            if flow.get(key):
                out.append(TimelineEntry(time=str(flow[key]), event=label))
    out.append(
        TimelineEntry(
            time=_iso(now),
            event=f"Alert status at report time: {alert.get('status', 'unknown')}",
        )
    )
    out.append(
        TimelineEntry(
            time=_iso(now), event="AI-assisted report generated; pending analyst review"
        )
    )
    return out


def _guard(text: str, allowed: set[str], counter: list[int]) -> str:
    cleaned, n = redact_ips(text, allowed)
    counter[0] += n
    return cleaned


def apply_guards(rep: LLMReport, allowed: set[str]) -> tuple[LLMReport, int]:
    """Pindai SEMUA field teks: IP di luar lab/konteks -> [redacted]. affectedHosts disaring ke IP yang sah."""
    n = [0]
    data = rep.model_dump()
    dropped = [h for h in data["affectedHosts"] if h not in allowed]
    n[0] += len(dropped)
    data["affectedHosts"] = [h for h in data["affectedHosts"] if h in allowed]
    for k in ("title", "summary", "modelLimitations"):
        data[k] = _guard(data[k], allowed, n)
    for e in data["evidence"]:
        e["description"] = _guard(e["description"], allowed, n)
    for a in data["recommendedActions"]:
        a["action"] = _guard(a["action"], allowed, n)
        a["rationale"] = _guard(a["rationale"], allowed, n)
    return LLMReport.model_validate(data), n[0]


def _validation_summary(exc: Exception) -> str:
    """Ringkasan error tanpa menyalin input (hindari memantulkan isi)."""
    if isinstance(exc, ValidationError):
        return "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
        )[:800]
    return "output was not valid JSON"


def _parse(raw: str) -> LLMReport:
    return LLMReport.model_validate_json(raw)


_IP_ACTION = re.compile(
    r"(same|that|this|source|display|sumber|tampilan|sama)\s+(display\s+|source\s+)?ip|"
    r"(block|blokir|deny|drop|filter)\w*\s+(the\s+)?(source|display|sumber|ip)|"
    r"ufw\s+(deny|reject|limit)\s+from|iptables[^\n]*\s-s\s",
    re.IGNORECASE,
)


def drop_ip_based_actions(rep: LLMReport, ctx: Json) -> tuple[LLMReport, int]:
    """Replay/mock: buang tindakan berbasis IP tampilan (guard sisi server; prompt sudah melarang)."""
    if not ctx.get("displayFieldsSynthetic"):
        return rep, 0
    keep = [
        a
        for a in rep.recommendedActions
        if not _IP_ACTION.search(f"{a.action} {a.rationale}")
    ]
    dropped = len(rep.recommendedActions) - len(keep)
    if dropped and keep:
        return rep.model_copy(
            update={
                "recommendedActions": [
                    a.model_copy(update={"order": i}) for i, a in enumerate(keep, 1)
                ]
            }
        ), dropped
    return rep, 0  # jangan mengosongkan seluruh tindakan (skema mewajibkan >= 1)


async def generate_report(
    provider: LLMProvider, context: Json, alert: Json, language: str = "en"
) -> IncidentReport:
    """Raise LLMError(reason). Output tidak valid: retry SEKALI dengan pesan error validasi, lalu invalid_output."""
    turns = report_turns(REPORT_REQUEST, context, language)
    system = (
        getattr(provider, "system_prompt", None) or report_system_prompt()
    )  # ollama: prompt kompak
    raw = await provider.generate_report(system, turns)
    try:
        parsed = _parse(raw)
    except (ValidationError, ValueError) as exc:
        logger.warning("laporan tidak valid, retry sekali alert=%s", alert["id"])
        fix = ChatTurn(
            "user",
            "Your previous JSON failed validation: "
            f"{_validation_summary(exc)}. Return the corrected JSON only.",
        )
        raw2 = await provider.generate_report(
            system, [*turns, ChatTurn("model", raw[:4000]), fix]
        )
        try:
            parsed = _parse(raw2)
        except (ValidationError, ValueError):
            raise LLMError("invalid_output") from None
    guarded, redacted = apply_guards(parsed, allowed_ips(context))
    if redacted:
        logger.warning(
            "guard IP: %d nilai diredaksi/dibuang alert=%s", redacted, alert["id"]
        )
    if context.get(
        "displayFieldsSynthetic"
    ):  # replay/mock: IP sumber hanya nilai tampilan, bukan "host terdampak"
        dst = (context.get("flow") or {}).get("dstIp")
        keep_hosts = [h for h in guarded.affectedHosts if h == dst] or (
            [dst] if dst else []
        )
        guarded = guarded.model_copy(update={"affectedHosts": keep_hosts})
    guarded, dropped = drop_ip_based_actions(guarded, context)
    if dropped:
        logger.warning(
            "guard aksi: %d tindakan berbasis IP tampilan dibuang alert=%s",
            dropped,
            alert["id"],
        )
    rel = build_reliability(context)
    if rel[
        "lowReliability"
    ]:  # revisi E: judul wajib mencerminkan keandalan rendah (server menjamin, bukan hanya prompt)
        guarded = guarded.model_copy(
            update={
                "title": report_title(context["prediction"]["class"], True, language)
            }
        )
    return IncidentReport(
        **guarded.model_dump(),
        severity=alert["severity"],
        timeline=build_timeline_i18n(context, alert, language, ai=True),
        analystNotes="",
    )
