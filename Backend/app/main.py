"""Entry point FastAPI IDSylox."""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.deps import check_origin
from app.core.logging import setup_logging
from app.db.session import init_db
from app.ml import artifacts as art
from app.mocks.store import MockStore
from app.routers import auth, data, incidents, misc, ws
from app.services.model_info import validate_dataset_info

VERSION = "0.1.0"
logger = logging.getLogger("idsylox")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()  # gagal start bila SECRET_KEY kosong di prod
    init_db()
    app.state.store = MockStore(art.class_names())
    try:
        validate_dataset_info()
    except (art.ArtifactError, KeyError, OSError) as exc:
        logger.warning("artefak model tidak dapat divalidasi: %s", exc)
    logger.info("startup env=%s cors=%s", settings.app_env, ",".join(settings.origins))
    yield


def create_app() -> FastAPI:
    setup_logging()
    settings = get_settings()
    app = FastAPI(title="IDSylox API", version=VERSION, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,  # tepat, bukan "*"
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    api = APIRouter(prefix="/api", dependencies=[Depends(check_origin)])

    @api.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env, "version": VERSION}

    for r in (auth.router, data.router, incidents.router, misc.router):
        api.include_router(r)
    app.include_router(api)
    # WebSocket tidak ikut dependency HTTP; memeriksa cookie sendiri.
    app.include_router(ws.router, prefix="/api")
    return app


app = create_app()
