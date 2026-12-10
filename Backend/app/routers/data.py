"""Dashboard, flows, alerts (mock). Semua butuh login."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from app.core.deps import CurrentUser
from app.db.session import get_session_factory
from app.ml import artifacts as art
from app.ml.runtime import runtime
from app.mocks import views
from app.mocks.detail import build_alert_detail
from app.mocks.store import secs
from app.routers.common import SEV_RANK, Json, Page, Size, Store, paginate
from app.schemas.api import AlertPatch
from app.services.alert_query import page_alerts
from app.services.model_info import build_model_info
from app.services.replay_detail import build_replay_alert_detail
from app.services.replay_store import ReplayStore

router = APIRouter(tags=["data"])


@router.get("/dashboard")
async def dashboard(_: CurrentUser, s: Store) -> Json:
    mi = build_model_info()
    writer = getattr(s, "writer", None)
    if (
        writer is not None
    ):  # agregat dibaca dari DB: pastikan data terbaru sudah ter-flush
        await writer.flush_now()

    def build() -> Json:
        with s.lock:
            return views.dashboard(s, mi)

    return await asyncio.to_thread(build)


@router.get("/flows")
def flows(
    _: CurrentUser,
    s: Store,
    page: Page = 1,
    pageSize: Size = 20,
    predictedClass: str | None = None,
    search: str | None = None,
) -> Json:
    if predictedClass and predictedClass not in s.class_names:
        raise HTTPException(status_code=422, detail="Unknown class")
    term = search.lower() if search else None
    with s.lock:
        items = [
            f
            for f in s.flows
            if (not predictedClass or f["predictedClass"] == predictedClass)
            and (
                not term
                or term in f"{f['srcIp']} {f['dstIp']} {f['dstPort']} {f['id']}".lower()
            )
        ]
        return paginate(items, page, pageSize)


@router.get("/alerts")
async def alerts(
    _: CurrentUser,
    s: Store,
    page: Page = 1,
    pageSize: Size = 20,
    ip: str | None = None,
    sinceMs: Annotated[int | None, Query(ge=0)] = None,
    sortBy: Literal[
        "timestamp", "severity", "attackClass", "confidence", "status"
    ] = "timestamp",
    sortDir: Literal["asc", "desc"] = "desc",
    severity: Literal["critical", "high", "medium", "low"] | None = None,
    attackClass: str | None = None,
    status: Literal["new", "investigating", "resolved", "false_positive"] | None = None,
    search: str | None = None,
) -> Json:
    if getattr(s, "repo", None) is not None and getattr(s, "writer", None) is not None:
        return await _alerts_from_db(
            s,
            page,
            pageSize,
            sortBy,
            sortDir,
            ip,
            sinceMs,
            severity,
            attackClass,
            status,
            search,
        )
    cutoff = datetime.now(UTC).timestamp() - sinceMs / 1000 if sinceMs else 0
    term = search.strip().lower() if search else None
    ipq = ip.strip() if ip else None

    def match(a: Json) -> bool:
        text = f"{a['id']} {a['srcIp']} {a['dstIp']} {a['srcPort']} {a['dstPort']} {a['attackClass']} {a['protocol']}"
        return (
            (not severity or a["severity"] == severity)
            and (not attackClass or a["attackClass"] == attackClass)
            and (not status or a["status"] == status)
            and (not ipq or ipq in a["srcIp"] or ipq in a["dstIp"])
            and (not cutoff or secs(a["timestamp"]) >= cutoff)
            and (not term or term in text.lower())
        )

    with s.lock:
        items = [a for a in s.alerts if match(a)]
        if sortBy == "severity":
            items.sort(key=lambda a: SEV_RANK[a["severity"]], reverse=sortDir == "desc")
        else:
            items.sort(key=lambda a: a[sortBy], reverse=sortDir == "desc")
        return paginate(items, page, pageSize)


@router.get("/alerts/{alert_id}")
def alert_detail(alert_id: str, _: CurrentUser, s: Store) -> Json:
    with s.lock:
        if isinstance(s, ReplayStore):
            assert runtime.pipeline is not None
            d = build_replay_alert_detail(s, alert_id, runtime.pipeline)
        else:
            d = build_alert_detail(s, alert_id, art.feature_ranking_names())
    if d is None:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    return d


@router.patch("/alerts/{alert_id}")
async def patch_alert(
    alert_id: str, body: AlertPatch, user: CurrentUser, s: Store
) -> Json:
    with s.lock:
        a = s.find_alert(alert_id)
        if a is None:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
        a["status"] = body.status  # cache memori (objek yang sama dilihat dashboard/WS)
        out = dict(a)
    writer = getattr(s, "writer", None)
    if (
        writer is not None
    ):  # status + status_updated_by + updated_at -> DB (setelah baris alert pasti ada)
        await writer.set_status(alert_id, body.status, user.id)
    return out


async def _alerts_from_db(
    s: Any,
    page: int,
    size: int,
    sort_by: str,
    sort_dir: str,
    ip: str | None,
    since_ms: int | None,
    severity: str | None,
    attack_class: str | None,
    status: str | None,
    search: str | None,
) -> Json:
    """Filter, sort, paginasi, dan total dieksekusi di SQL. Alert baru yang belum ter-flush di-flush dulu
    (maks beberapa ms) supaya daftar konsisten dengan WS live."""
    await s.writer.flush_now()

    def run() -> Json:
        return page_alerts(
            get_session_factory(),
            page=page,
            size=size,
            sort_by=sort_by,
            sort_dir=sort_dir,
            ip=ip,
            since_ms=since_ms,
            severity=severity,
            attack_class=attack_class,
            status=status,
            search=search,
        )

    return await asyncio.to_thread(run)
