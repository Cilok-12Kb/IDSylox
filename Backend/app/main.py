"""Entry point FastAPI IDSylox."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.body_limit import BodyLimitMiddleware
from app.core.config import Settings, get_settings
from app.core.deps import check_origin
from app.core.logging import setup_logging
from app.db.session import checkpoint_wal, close_db, get_session_factory, init_db
from app.llm.ollama_client import OllamaProvider
from app.llm.usage import restore_last_error
from app.ml import artifacts as art
from app.ml.runtime import runtime
from app.mocks.store import MockStore
from app.reports.importer import import_reports_index
from app.routers import assistant, auth, data, incidents, misc, predict, reports, ws
from app.services.alert_repo import AlertRepo
from app.services.alert_writer import AlertWriter
from app.services.incident_repo import seed_incident_seq
from app.services.live import LiveHub, ReplayFeeder
from app.services.model_info import validate_dataset_info
from app.services.replay_resume import plan_resume
from app.services.replay_source import load_replay, resolve_replay_path
from app.services.replay_store import SOURCE_LABEL, ReplayStore

VERSION = "0.2.0"
MAX_PREDICT_BODY = 2 * 1024 * 1024  # 2 MB
logger = logging.getLogger("idsylox")


async def _start_replay(app: FastAPI, settings: Settings) -> None:
    """Muat CSV replay, prefill store, jalankan feeder sebagai background task."""
    a = art.pipeline_artifacts()
    path, fallback = resolve_replay_path(settings, a)
    info = await asyncio.to_thread(load_replay, path, a, settings.replay_seed, fallback)
    assert runtime.pipeline is not None
    repo = AlertRepo()
    store = ReplayStore(a, info, settings.replay_seed, repo)
    # Alert/flow dipersistenkan untuk semua sumber selain mock. Penulis batch = satu thread khusus.
    writer = AlertWriter(
        retention_days=settings.alert_retention_days,
        max_rows=settings.alert_max_rows,
        on_pruned=store.forget_alerts,
    )
    store.writer = writer
    writer.start()
    app.state.alert_writer = writer
    loaded = await asyncio.to_thread(store.hydrate, 5000)  # SEBELUM prefill
    plan = await asyncio.to_thread(
        plan_resume, repo, path, settings.replay_seed, settings.replay_reset_on_start
    )
    feeder = ReplayFeeder(
        store,
        info,
        runtime.pipeline,
        app.state.hub,
        settings.replay_interval_sec,
        start=plan.start,
    )
    if plan.reason == "resumed":
        # Lanjut dari posisi tersimpan: TANPA prefill ulang baris yang sudah diproses.
        pass
    else:  # mulai dari awal (baru / reset / CSV berganti): prefill seperti biasa
        await feeder.prefill()
    app.state.store = store
    app.state.live_info = {
        "file": path.name,
        "rows": len(info.rows),
        "skipped": info.skipped,
        "fallback": fallback,
        "classDistribution": info.class_distribution,
        "label": SOURCE_LABEL,
        "seed": settings.replay_seed,
    }
    app.state.replay_plan = plan
    app.state.feeder = feeder
    app.state.feeder_task = asyncio.create_task(feeder.run(), name="replay-feeder")
    logger.info(
        "alert dimuat dari DB: %d (lanjut dari alert_seq=%d)", loaded, store.alert_seq
    )
    logger.info(
        "replay siap: file=%s baris=%d dilewati=%d distribusi=%s",
        path.name,
        len(info.rows),
        info.skipped,
        info.class_distribution,
    )


def _import_reports_index(settings: Settings) -> None:
    """Impor index.json lama ke tabel reports (idempoten). Gagal tidak menghentikan startup."""
    try:
        import_reports_index(get_session_factory(), settings.reports_path)
    except Exception:
        logger.exception(
            "impor index.json laporan gagal (dicoba lagi saat start berikutnya)"
        )


def _seed_incident_seq() -> None:
    """incident_seq >= nomor INC tertinggi yang dirujuk laporan/chat/insiden (ID lama tidak dipakai ulang)."""
    try:
        value = seed_incident_seq()
        logger.info(
            "incident_seq=%d (nomor insiden berikutnya INC-%04d)", value, value + 1
        )
    except Exception:
        logger.exception("seed incident_seq gagal")


def _start_llm_warmup(app: FastAPI, settings: Settings) -> asyncio.Task[None] | None:
    """Warm-up Ollama di background (num_predict=1). Gagal hanya dicatat; app tetap jalan."""
    if settings.llm_provider != "ollama" or not settings.llm_configured:
        return None
    provider = OllamaProvider(settings)
    app.state.llm_client = (settings.llm_fingerprint, provider)
    return asyncio.create_task(provider.warm_up(), name="ollama-warmup")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()  # gagal start bila SECRET_KEY kosong di prod
    init_db()
    _import_reports_index(settings)
    _seed_incident_seq()
    app.state.hub = LiveHub()
    app.state.store = MockStore(art.class_names())
    app.state.live_info = None
    app.state.feeder_task = None
    app.state.alert_writer = None
    try:
        validate_dataset_info()
    except (art.ArtifactError, KeyError, OSError) as exc:
        logger.warning("artefak model tidak dapat divalidasi: %s", exc)
    # Model + warm-up + benchmark SEKALI. Gagal -> app tidak start (ArtifactError dengan pesan jelas).
    try:
        await asyncio.to_thread(runtime.start)
        if settings.live_source == "replay":
            await _start_replay(app, settings)
    except art.ArtifactError as exc:
        logger.error("STARTUP GAGAL: %s", exc)
        raise
    logger.info(
        "startup env=%s live_source=%s cors=%s llm=%s",
        settings.app_env,
        settings.live_source,
        ",".join(settings.origins),
        settings.llm_provider,
    )
    try:
        restore_last_error(settings)  # cooldown kuota yang masih aktif -> lastError
    except Exception:
        logger.warning("pemulihan status cooldown gagal", exc_info=True)
    warm_task = _start_llm_warmup(app, settings)
    try:
        yield
    finally:
        if warm_task is not None:
            warm_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await warm_task
        cached = getattr(app.state, "llm_client", None)
        if cached is not None and hasattr(cached[1], "aclose"):
            await cached[1].aclose()
        task: asyncio.Task[None] | None = app.state.feeder_task
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        writer: AlertWriter | None = getattr(app.state, "alert_writer", None)
        if writer is not None:  # flush terakhir SEBELUM checkpoint WAL dan close_db()
            await writer.stop()
            await asyncio.to_thread(checkpoint_wal)
        close_db()  # checkpoint WAL + tutup koneksi; engine dibuat ulang bila dibutuhkan lagi


def health_payload(app: FastAPI, settings: Settings) -> dict[str, Any]:
    info = getattr(app.state, "live_info", None)
    return {
        "status": "ok",
        "env": settings.app_env,
        "version": VERSION,
        "model": runtime.status,
        "liveSource": settings.live_source,
        "liveSourceInfo": info if settings.live_source == "replay" else None,
    }


def create_app() -> FastAPI:
    setup_logging()
    settings = get_settings()
    app = FastAPI(title="IDSylox API", version=VERSION, lifespan=lifespan)
    app.add_middleware(
        BodyLimitMiddleware,
        limit_bytes=MAX_PREDICT_BODY,
        path_prefixes=("/api/predict",),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,  # tepat, bukan "*"
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Confirm-Password"],
    )
    api = APIRouter(prefix="/api", dependencies=[Depends(check_origin)])

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """422 standar FastAPI; khusus /assistant/chat nilai input TIDAK dipantulkan (hanya loc + msg + type)."""
        errors = exc.errors()
        if request.url.path.endswith("/assistant/chat"):
            errors = [
                {"type": e.get("type"), "loc": e.get("loc"), "msg": e.get("msg")}
                for e in errors
            ]
        return JSONResponse(
            status_code=422, content={"detail": jsonable_encoder(errors)}
        )

    @api.get("/health", tags=["health"])
    def health() -> dict[str, Any]:
        return health_payload(app, settings)

    for r in (
        auth.router,
        data.router,
        incidents.router,
        misc.router,
        assistant.router,
        reports.router,
        predict.router,
    ):
        api.include_router(r)
    app.include_router(api)
    # WebSocket tidak ikut dependency HTTP; memeriksa cookie sendiri.
    app.include_router(ws.router, prefix="/api")
    return app


app = create_app()
