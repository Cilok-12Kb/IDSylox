"""Insiden (mock)."""
# ruff: noqa: N803
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from app.core.deps import CurrentUser
from app.mocks.assistant import full_report
from app.routers.common import Json, Store
from app.schemas.api import IncidentCreate, IncidentPatch

router = APIRouter(tags=["incidents"])


@router.get("/incidents")
def incidents(
    _: CurrentUser, s: Store, status: str | None = None, severity: str | None = None,
    attackClass: str | None = None,
) -> list[Json]:
    with s.lock:
        return [
            i for i in s.incidents
            if (not status or i["status"] == status) and (not severity or i["severity"] == severity)
            and (not attackClass or i["attackClass"] == attackClass)
        ]


@router.get("/incidents/{incident_id}")
def incident_detail(incident_id: str, _: CurrentUser, s: Store) -> Json:
    with s.lock:
        inc = next((i for i in s.incidents if i["id"] == incident_id), None)
        if inc is None:
            raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
        ids = set(inc["alertIds"])
        return {"incident": inc, "alerts": [a for a in s.alerts if a["id"] in ids]}


@router.patch("/incidents/{incident_id}")
def patch_incident(incident_id: str, body: IncidentPatch, _: CurrentUser, s: Store) -> Json:
    with s.lock:
        inc = next((i for i in s.incidents if i["id"] == incident_id), None)
        if inc is None:
            raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
        inc["status"] = body.status
        return dict(inc)


@router.post("/incidents", status_code=201)
def create_incident(body: IncidentCreate, response: Response, _: CurrentUser, s: Store) -> Json:
    """Simpan laporan AI sebagai insiden. Idempoten per alert (200 bila sudah ada)."""
    with s.lock:
        a = next((x for x in s.alerts if x["id"] == body.alertId), None)
        if a is None:
            raise HTTPException(status_code=404, detail=f"Alert {body.alertId} not found")
        existing = next((i for i in s.incidents if i.get("source") == "ai_report" and a["id"] in i["alertIds"]), None)
        if existing:
            response.status_code = 200
            return existing
        parent = next((i for i in s.incidents if i["id"] == a["incidentId"]), None) if a["incidentId"] else None
        inc: Json = {
            "id": f"INC-{len(s.incidents) + 1:04d}",
            "title": f"[AI report] {a['attackClass']} from {a['srcIp']} against {a['dstIp']}",
            "attackClass": a["attackClass"], "severity": a["severity"], "status": "open",
            "srcIp": a["srcIp"], "dstIp": a["dstIp"], "startedAt": a["timestamp"], "endedAt": a["timestamp"],
            "alertIds": [a["id"]], "alertCount": 1, "mitre": parent["mitre"] if parent else [],
            "summary": f"AI-generated report for {a['id']}. Requires analyst review.",
            "source": "ai_report", "report": body.report or full_report(a),
        }
        s.incidents.insert(0, inc)
        return inc
