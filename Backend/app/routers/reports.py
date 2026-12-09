"""Laporan insiden sebagai PDF: buat (LLM/template) + versi, daftar, metadata, unduh, hapus (konfirmasi password)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.confirm import ConfirmHeader, audit, confirm_password
from app.core.deps import CurrentUser
from app.reports.service import create_incident_report
from app.reports.store import ReportStore, get_report_store
from app.routers.common import Json, Store, paginate

router = APIRouter(tags=["reports"])
Cfg = Annotated[Settings, Depends(get_settings)]


class ReportCreate(BaseModel):
    language: Literal["id", "en"] = "en"


def _store(cfg: Settings) -> ReportStore:
    return get_report_store(str(cfg.reports_path))


def _item(cfg: Settings, report_id: str) -> Json:
    item = _store(cfg).get(report_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return item


@router.post("/incidents/{incident_id}/reports", status_code=201)
async def create_report(
    incident_id: str,
    body: ReportCreate,
    request: Request,
    user: CurrentUser,
    s: Store,
    cfg: Cfg,
) -> Json:
    """Buat laporan versi baru (AI; template bila AI tidak tersedia) dan render PDF-nya."""
    return await create_incident_report(
        request=request,
        cfg=cfg,
        store=_store(cfg),
        s=s,
        incident_id=incident_id,
        language=body.language,
        user_id=user.id,
        user_name=user.name,
    )


@router.get("/reports")
def list_reports(
    _: CurrentUser,
    cfg: Cfg,
    search: str = "",
    severity: str = "",
    cls: Annotated[str, Query(alias="class")] = "",
    aiGenerated: bool | None = None,
    incidentId: str = "",
    page: Annotated[int, Query(ge=1)] = 1,
    pageSize: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Json:
    items = _store(cfg).list(
        search=search,
        severity=severity,
        cls=cls,
        ai=aiGenerated,
        incident_id=incidentId,
    )
    return paginate(items, page, pageSize)


@router.get("/reports/{report_id}")
def report_meta(report_id: str, _: CurrentUser, cfg: Cfg) -> Json:
    item = _item(cfg, report_id)
    versions = _store(cfg).list(incident_id=str(item["incidentId"]))
    return {
        **ReportStore.public(item),
        "versions": [
            {
                "reportId": v["reportId"],
                "version": v["version"],
                "createdAt": v["createdAt"],
                "aiGenerated": v["aiGenerated"],
            }
            for v in sorted(versions, key=lambda v: -int(v["version"]))
        ],
    }


@router.get("/reports/{report_id}/pdf")
def report_pdf(
    report_id: str, _: CurrentUser, cfg: Cfg, download: bool = False
) -> Response:
    item = _item(cfg, report_id)
    path = _store(cfg).pdf_path(item)
    if path is None:
        raise HTTPException(status_code=404, detail="Report file not found")
    headers: dict[str, Any] = {
        "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{item["file"]}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    return Response(
        content=path.read_bytes(), media_type="application/pdf", headers=headers
    )


@router.delete("/reports/{report_id}", status_code=204)
def delete_report(
    report_id: str, user: CurrentUser, confirm: ConfirmHeader, cfg: Cfg
) -> Response:
    confirm_password(user, confirm, "report.delete", report_id)
    if not _store(cfg).delete(report_id):
        audit(user.id, "report.delete", report_id, "not_found")
        raise HTTPException(status_code=404, detail="Report not found")
    audit(user.id, "report.delete", report_id, "ok")
    return Response(status_code=204)
