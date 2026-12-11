"""Insiden. Mode replay/sensor: tabel `incidents` + `incident_alerts` (DB) adalah sumber kebenaran.
Mode mock: tetap in-memory (data acak tidak dipersistenkan). Bentuk JSON sama di kedua mode."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.core.config import Settings, get_settings
from app.core.deps import CurrentUser
from app.llm.base import LLMError
from app.llm.context import build_alert_context
from app.llm.providers import charge_rate_limit, get_provider
from app.llm.render import report_markdown
from app.llm.report import generate_report
from app.llm.state import last_error
from app.ml.runtime import runtime
from app.mocks.assistant import full_report
from app.mocks.store import MockStore
from app.routers.common import Json, Store
from app.schemas.api import IncidentCreate, IncidentPatch
from app.services.incident_repo import IncidentRepo

logger = logging.getLogger("idsylox.incidents")
router = APIRouter(tags=["incidents"])


def _repo(s: MockStore) -> IncidentRepo | None:
    """Repo DB bila store dipersistenkan (replay/sensor); None = mode mock (memori)."""
    return getattr(s, "incident_repo", None)  # type: ignore[no-any-return]


def _missing(incident_id: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Incident {incident_id} not found")


@router.get("/incidents")
async def incidents(
    _: CurrentUser,
    s: Store,
    status: str | None = None,
    severity: str | None = None,
    attackClass: str | None = None,
) -> list[Json]:
    repo = _repo(s)
    if repo is not None:
        return await asyncio.to_thread(repo.list, status, severity, attackClass)
    with s.lock:
        return [
            i
            for i in s.incidents
            if (not status or i["status"] == status)
            and (not severity or i["severity"] == severity)
            and (not attackClass or i["attackClass"] == attackClass)
        ]


@router.get("/incidents/{incident_id}")
async def incident_detail(incident_id: str, _: CurrentUser, s: Store) -> Json:
    repo = _repo(s)
    if repo is not None:
        inc = await asyncio.to_thread(repo.get, incident_id)
        if inc is None:
            raise _missing(incident_id)
        alerts = await asyncio.to_thread(repo.alerts_of, inc["alertIds"])
        return {"incident": inc, "alerts": alerts}
    with s.lock:
        inc = next((i for i in s.incidents if i["id"] == incident_id), None)
        if inc is None:
            raise _missing(incident_id)
        ids = set(inc["alertIds"])
        return {"incident": inc, "alerts": [a for a in s.alerts if a["id"] in ids]}


@router.patch("/incidents/{incident_id}")
async def patch_incident(
    incident_id: str, body: IncidentPatch, user: CurrentUser, s: Store
) -> Json:
    repo = _repo(s)
    if repo is not None:  # status + updated_by + updated_at -> DB
        out = await asyncio.to_thread(
            repo.set_status, incident_id, body.status, user.id
        )
        if out is None:
            raise _missing(incident_id)
        return out  # type: ignore[no-any-return]
    with s.lock:
        inc = next((i for i in s.incidents if i["id"] == incident_id), None)
        if inc is None:
            raise _missing(incident_id)
        inc["status"] = body.status
        return dict(inc)


def _find(s: MockStore, alert_id: str) -> tuple[Json, Json | None, Json | None]:
    """(alert, laporan ai yang sudah ada, konteks) di bawah lock."""
    repo = _repo(s)
    with s.lock:
        a = s.find_alert(alert_id)
        if a is None:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
        alert = dict(a)
        existing = (
            repo.find_ai_report_for_alert(alert_id)
            if repo is not None
            else next(
                (
                    i
                    for i in s.incidents
                    if i.get("source") == "ai_report" and a["id"] in i["alertIds"]
                ),
                None,
            )
        )
        return alert, existing, build_alert_context(s, alert_id, runtime.pipeline)


async def _ai_report(
    request: Request, user_id: str, cfg: Settings, alert: Json, ctx: Json | None
) -> tuple[str | None, Json | None, Json]:
    """(markdown, reportData, reportMeta). markdown None = pakai template."""
    block = cfg.assistant_block_reason
    provider = get_provider(request, cfg)
    if provider is None or ctx is None:
        return (
            None,
            None,
            {
                "aiGenerated": False,
                "model": None,
                "fallback": True,
                "reason": block or "not_configured",
            },
        )
    charge_rate_limit(user_id, cfg, provider)
    try:
        rep = await generate_report(provider, ctx, alert)
    except LLMError as exc:
        logger.warning("laporan fallback alert=%s reason=%s", alert["id"], exc.reason)
        last_error.set(exc.reason, exc.retry_after)
        return (
            None,
            None,
            {
                "aiGenerated": False,
                "model": None,
                "fallback": True,
                "reason": exc.reason,
            },
        )
    last_error.clear()
    return (
        report_markdown(rep),
        rep.model_dump(),
        {
            "aiGenerated": True,
            "model": provider.model,
            "provider": provider.name,
            "fallback": False,
            "reason": None,
        },
    )


@router.post("/incidents", status_code=201)
async def create_incident(
    body: IncidentCreate,
    request: Request,
    response: Response,
    user: CurrentUser,
    s: Store,
    cfg: Annotated[Settings, Depends(get_settings)],
) -> Json:
    """Simpan laporan sebagai insiden. Idempoten per alert (200 bila sudah ada).

    `generate=true`: laporan terstruktur dari Gemini (validasi Pydantic); gagal -> template + flag fallback.
    """
    a, existing, ctx = _find(s, body.alertId)
    if existing and not (
        body.generate and (existing.get("reportMeta") or {}).get("fallback")
    ):
        response.status_code = 200
        return existing
    # Laporan template (AI tidak tersedia saat itu) boleh diganti lewat generate=true; id insiden dipertahankan.
    report_text, report_data, meta = (
        body.report,
        None,
        {"aiGenerated": False, "model": None, "fallback": False, "reason": None},
    )
    if body.generate:
        report_text, report_data, meta = await _ai_report(request, user.id, cfg, a, ctx)
    repo = _repo(s)
    if repo is not None:
        return await _create_in_db(
            repo, s, response, user.id, a, existing, report_text, report_data, meta
        )
    with s.lock:
        current = next(
            (
                i
                for i in s.incidents
                if i.get("source") == "ai_report" and a["id"] in i["alertIds"]
            ),
            None,
        )
        if (
            current is not None and existing is None
        ):  # permintaan paralel sudah membuatnya
            response.status_code = 200
            return current
        if (
            current is not None
        ):  # ganti isi laporan template dengan hasil terbaru (id & status tetap)
            if meta.get("fallback"):
                response.status_code = 200
                return current
            current.update(
                {
                    "report": report_text or current["report"],
                    "reportData": report_data,
                    "reportMeta": meta,
                    "title": f"[AI report] {a['attackClass']} from {a['srcIp']} "
                    f"against {a['dstIp']}",
                }
            )
            response.status_code = 200
            return current
        parent = (
            next((i for i in s.incidents if i["id"] == a["incidentId"]), None)
            if a["incidentId"]
            else None
        )
        inc: Json = {
            "id": f"INC-{len(s.incidents) + 1:04d}",
            "title": f"[AI report] {a['attackClass']} from {a['srcIp']} against {a['dstIp']}",
            "attackClass": a["attackClass"],
            "severity": a["severity"],
            "status": "open",
            "srcIp": a["srcIp"],
            "dstIp": a["dstIp"],
            "startedAt": a["timestamp"],
            "endedAt": a["timestamp"],
            "alertIds": [a["id"]],
            "alertCount": 1,
            "mitre": parent["mitre"] if parent else [],
            "summary": f"AI-generated report for {a['id']}. Requires analyst review.",
            "source": "ai_report",
            "report": report_text or full_report(a),
            "reportData": report_data,
            "reportMeta": meta,
        }
        s.incidents.insert(0, inc)
        return inc


async def _create_in_db(
    repo: IncidentRepo,
    s: MockStore,
    response: Response,
    user_id: str,
    alert: Json,
    existing: Json | None,
    report_text: str | None,
    report_data: Json | None,
    meta: Json,
) -> Json:
    """Buat/ganti insiden `ai_report` di DB. ID + incident_alerts + alerts.incident_id dalam SATU transaksi."""
    writer = getattr(s, "writer", None)
    if (
        writer is not None
    ):  # baris alert harus ada di DB (FK alerts.incident_id, incident_alerts)
        await writer.flush_if_pending()
    if existing is not None:
        # Laporan template boleh diganti hasil AI (generate=true); id & status insiden dipertahankan.
        if meta.get("fallback"):
            response.status_code = 200
            return existing
        out = await asyncio.to_thread(
            repo.replace_report,
            existing["id"],
            alert,
            report_text,
            report_data,
            meta,
            user_id,
        )
        response.status_code = 200
        return out or existing
    parent_mitre: list[Json] = []
    if alert.get("incidentId"):
        parent = await asyncio.to_thread(repo.get, alert["incidentId"])
        parent_mitre = parent["mitre"] if parent else []
    inc, created = await asyncio.to_thread(
        repo.create_ai_report,
        alert,
        parent_mitre,
        report_text or full_report(alert),
        report_data,
        meta,
        user_id,
    )
    if not created:  # permintaan paralel sudah membuatnya
        response.status_code = 200
    return inc
