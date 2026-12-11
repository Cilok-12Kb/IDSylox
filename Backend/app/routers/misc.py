"""Hosts, network, search, sensor, notifikasi, settings, assistant (mock) dan halaman Model (asli)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.core.confirm import ConfirmHeader, audit, confirm_password
from app.core.deps import CurrentUser
from app.ml.artifacts import ArtifactError
from app.mocks import infra, views
from app.mocks.lab import INTERFACE_OPTIONS
from app.routers.common import Json, Store
from app.schemas.api import SettingsUpdate
from app.services.model_info import build_model_info
from app.services.replay_store import ReplayStore

router = APIRouter()


@router.get("/hosts", tags=["data"])
def hosts(_: CurrentUser, s: Store) -> list[Json]:
    return s.hosts


@router.get("/network/topology", tags=["data"])
def topology(_: CurrentUser, s: Store) -> Json:
    with s.lock:
        return views.topology(s)


@router.get("/sensor/status", tags=["data"])
def sensor(_: CurrentUser, s: Store) -> Json:
    if isinstance(s, ReplayStore):
        return {**infra.sensor(), "name": "replay", "source": "replay"}
    return infra.sensor()


@router.get("/notifications", tags=["data"])
def notifications(_: CurrentUser, s: Store) -> list[Json]:
    with s.lock:
        return infra.notifications(s)


def _search_incidents(s: Store, term: str) -> list[Json]:
    repo = getattr(s, "incident_repo", None)
    if repo is not None:
        return repo.search(term, 4)  # type: ignore[no-any-return]
    return [
        i
        for i in s.incidents
        if term in f"{i['id']} {i['title']} {i['attackClass']}".lower()
    ][:4]


@router.get("/search", tags=["data"])
def search(_: CurrentUser, s: Store, q: str = "") -> Json:
    term = q.strip().lower()
    if not term:
        return {"alerts": [], "incidents": [], "ips": []}
    with s.lock:
        counts: dict[str, int] = {}
        for a in s.alerts:
            counts[a["srcIp"]] = counts.get(a["srcIp"], 0) + 1
            counts[a["dstIp"]] = counts.get(a["dstIp"], 0) + 1
        for h in s.hosts:
            counts.setdefault(h["ip"], 0)
        names = {h["ip"]: h["hostname"] for h in s.hosts}
        ips = [
            {"ip": ip, "alerts": n, **({"label": names[ip]} if ip in names else {})}
            for ip, n in counts.items()
            if term in ip or term in names.get(ip, "").lower()
        ]
        return {
            "alerts": [
                a
                for a in s.alerts
                if term
                in f"{a['id']} {a['srcIp']} {a['dstIp']} {a['attackClass']} {a['dstPort']}".lower()
            ][:6],
            "incidents": _search_incidents(s, term),
            "ips": sorted(ips, key=lambda x: -x["alerts"])[:5],
        }


def _settings_out(s: Store, cfg: Settings) -> Json:
    return {
        **s.settings,
        "notifications": dict(s.settings["notifications"]),
        "geminiKeyConfigured": bool(cfg.gemini_api_key),
    }


@router.get("/settings", tags=["settings"])
def get_app_settings(
    _: CurrentUser, s: Store, cfg: Annotated[Settings, Depends(get_settings)]
) -> Json:
    return {"settings": _settings_out(s, cfg), "interfaces": INTERFACE_OPTIONS}


@router.put("/settings", tags=["settings"])
def put_app_settings(
    body: SettingsUpdate,
    user: CurrentUser,
    confirm: ConfirmHeader,
    s: Store,
    cfg: Annotated[Settings, Depends(get_settings)],
) -> Json:
    confirm_password(user, confirm, "settings.update", "settings")
    audit(user.id, "settings.update", "settings", "ok")
    with s.lock:
        data = body.model_dump(
            exclude_none=True, exclude={"geminiApiKey"}
        )  # key hanya dari env di B1
        s.settings.update(data)
        return _settings_out(s, cfg)


@router.get("/model", tags=["model"])
def model(_: CurrentUser) -> Json:
    """Metrik ASLI dari artefak model (bukan mock)."""
    try:
        return build_model_info()
    except (ArtifactError, KeyError, OSError) as exc:
        raise HTTPException(
            status_code=503, detail=f"Model artifacts unavailable: {exc}"
        ) from exc
