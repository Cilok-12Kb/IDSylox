"""Pembuatan laporan PDF satu insiden: konteks -> (LLM | template) -> PDF versi baru. Dipakai router."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from fastapi import HTTPException, Request

from app.core.config import Settings
from app.llm.base import LLMError
from app.llm.context import build_alert_context
from app.llm.providers import charge_rate_limit, get_provider
from app.llm.render import report_markdown
from app.llm.report import generate_report
from app.llm.schemas import IncidentReport
from app.llm.state import last_error
from app.ml.runtime import runtime
from app.reports.model import ReportMeta
from app.reports.pdf import render_incident_pdf
from app.reports.snapshot import build_snapshot
from app.reports.store import ReportStore
from app.reports.template import build_template_report

logger = logging.getLogger("idsylox.reports")
Json = dict[str, Any]


async def create_incident_report(
    *,
    request: Request,
    cfg: Settings,
    store: ReportStore,
    s: Any,
    incident_id: str,
    language: str,
    user_id: str,
    user_name: str,
) -> Json:
    """Buat laporan (AI atau template bila AI tidak tersedia) lalu render PDF versi baru."""
    irepo = getattr(s, "incident_repo", None)
    inc = (
        await asyncio.to_thread(irepo.get, incident_id)
        if irepo is not None
        else next((i for i in s.incidents if i["id"] == incident_id), None)
    )
    if inc is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    with s.lock:
        alert = next(
            (dict(a) for aid in inc["alertIds"] if (a := s.find_alert(aid))), None
        )
        if alert is None:
            raise HTTPException(
                status_code=404,
                detail="The alert of this incident is no longer available",
            )
        ctx = build_alert_context(s, alert["id"], runtime.pipeline)
        snap = build_snapshot(s, alert["id"], runtime.pipeline, ctx)
    if ctx is None or snap is None:
        raise HTTPException(status_code=404, detail="Alert context unavailable")

    report: IncidentReport | None = None
    reason: str | None = cfg.assistant_block_reason
    provider = get_provider(request, cfg)
    if provider is not None:
        charge_rate_limit(
            user_id, cfg, provider
        )  # hanya request yang benar-benar menuju LLM yang dihitung
        try:
            report = await generate_report(provider, ctx, alert, language)
            reason = None
            last_error.clear()
        except LLMError as exc:
            reason = exc.reason
            last_error.set(exc.reason, exc.retry_after)
            logger.warning(
                "laporan %s memakai template reason=%s", incident_id, exc.reason
            )
    ai = report is not None
    if report is None:
        report = build_template_report(ctx, alert, language, reason or "unknown")
    final = report

    def build(version: int, created: datetime) -> tuple[bytes, Json]:
        meta = ReportMeta(
            incident_id=incident_id,
            version=version,
            created_at=created,
            created_by=user_name,
            provider=provider.name if (ai and provider) else None,
            model=provider.model if (ai and provider) else None,
            ai_generated=ai,
            fallback_reason=None if ai else (reason or "unknown"),
            language=language,
        )
        pdf = render_incident_pdf(final, snap, meta)
        return pdf, {
            "alertId": alert["id"],
            "createdBy": user_name,
            "provider": meta.provider,
            "model": meta.model,
            "aiGenerated": ai,
            "fallbackReason": meta.fallback_reason,
            "severity": snap.severity,
            "predictedClass": snap.predicted_class,
            "language": language,
        }

    item: Json = await asyncio.to_thread(store.create, incident_id, build, user_id)
    meta_out: Json = {
        "aiGenerated": ai,
        "model": item["model"],
        "provider": item["provider"],
        "fallback": not ai,
        "reason": item["fallbackReason"],
    }
    if (
        irepo is not None
    ):  # insiden di DB: report/reportMeta/latestReportId disinkronkan di sana
        await asyncio.to_thread(
            irepo.set_latest_report,
            incident_id,
            item["reportId"],
            meta_out,
            report_markdown(final),
        )
        return item
    with s.lock:  # mode mock: sinkronkan insiden memori (Incident Detail memakai report/reportMeta)
        inc["report"] = report_markdown(final)
        inc["reportMeta"] = meta_out
        inc["latestReportId"] = item["reportId"]
    return item
