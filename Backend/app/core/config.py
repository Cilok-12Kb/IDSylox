"""Konfigurasi aplikasi dari environment variable (pydantic-settings)."""
from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Semua path relatif terhadap folder Backend (atau diambil dari env).
BACKEND_DIR = Path(__file__).resolve().parents[2]

logger = logging.getLogger("idsylox.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "prod"] = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    artifact_dir: str = "models"
    database_url: str = "sqlite:///data/idsylox.db"
    secret_key: str = ""
    cors_origins: str = "http://localhost:5173"
    gemini_api_key: str = ""
    # Sumber data live: replay = flow dataset lewat pipeline ASLI; mock = data B1.
    live_source: Literal["mock", "replay"] = "replay"
    # Kosong = otomatis: data/replay/replay_test_sample.csv bila ada, kalau tidak models/golden_test_raw.csv.
    replay_csv: str = ""
    replay_interval_sec: float = Field(default=3.0, gt=0)
    replay_seed: int = 42

    @model_validator(mode="after")
    def _check_secret(self) -> "Settings":
        if not self.secret_key:
            if self.app_env == "prod":
                raise ValueError("SECRET_KEY wajib diisi saat APP_ENV=prod")
            # Dev: kunci sementara; sesi login hilang setiap server restart.
            self.secret_key = secrets.token_urlsafe(48)
            logger.warning("SECRET_KEY kosong: memakai kunci acak sementara (hanya dev)")
        if "*" in self.origins:
            raise ValueError("CORS_ORIGINS tidak boleh berisi '*'")
        return self

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"

    @property
    def artifact_path(self) -> Path:
        p = Path(self.artifact_dir)
        return p if p.is_absolute() else BACKEND_DIR / p

    @property
    def self_origins(self) -> list[str]:
        """Alamat backend sendiri (untuk Swagger /docs), hanya dipakai saat dev."""
        return [f"http://localhost:{self.port}", f"http://127.0.0.1:{self.port}"]

    @property
    def sqlalchemy_url(self) -> str:
        """URL sqlite relatif diubah menjadi relatif terhadap folder Backend."""
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and not self.database_url.startswith(prefix + "/"):
            rel = self.database_url[len(prefix):]
            if rel and rel != ":memory:" and not Path(rel).is_absolute():
                return prefix + (BACKEND_DIR / rel).as_posix()
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
