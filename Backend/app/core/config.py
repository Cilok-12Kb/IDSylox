"""Konfigurasi aplikasi dari environment variable (pydantic-settings)."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Semua path relatif terhadap folder Backend (atau diambil dari env).
BACKEND_DIR = Path(__file__).resolve().parents[2]

logger = logging.getLogger("idsylox.config")
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["dev", "prod"] = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    artifact_dir: str = "models"
    database_url: str = "sqlite:///data/idsylox.db"
    secret_key: str = ""
    cors_origins: str = "http://localhost:5173"
    # Provider LLM: none (template saja) | ollama (lokal) | gemini (cloud, opsional).
    llm_provider: Literal["none", "ollama", "gemini"] = "none"
    # Ollama (lokal). Nama model TIDAK punya default di kode. Hanya 127.0.0.1/localhost yang diizinkan.
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = ""
    ollama_num_ctx: int = Field(default=8192, ge=1024)
    ollama_think: bool = False
    ollama_keep_alive: str = "10m"
    ollama_timeout_sec: float = Field(default=120.0, gt=0)
    ollama_chat_max_tokens: int = Field(default=900, ge=16)
    ollama_report_max_tokens: int = Field(default=1200, ge=16)
    gemini_api_key: str = ""
    # Model TIDAK punya default di kode: isi di .env (lihat scripts/list_gemini_models.py).
    gemini_model: str = ""
    gemini_timeout_sec: float = Field(default=30.0, gt=0)
    # Hanya untuk provider gemini (kuota tier gratis kecil).
    gemini_rate_limit_per_min: int = Field(default=4, ge=1)
    gemini_daily_request_budget: int = Field(default=18, ge=1)
    gemini_quota_cooldown_sec: float = Field(default=60.0, ge=1)
    # Parameter generasi (satu tempat; jangan hardcode di modul lain).
    gemini_chat_temperature: float = Field(default=0.2, ge=0, le=2)
    gemini_chat_max_tokens: int = Field(default=3000, ge=64)
    # Thinking (gemini-3.x: thinking_level). Thinking tokens ikut menghabiskan max_output_tokens.
    # "" = tidak dikirim (default model, bisa sangat boros). Diukur: docs/ASSISTANT.md bagian 13.
    gemini_chat_thinking: Literal["", "minimal", "low", "medium", "high", "xhigh"] = (
        "low"
    )
    gemini_report_thinking: Literal["", "minimal", "low", "medium", "high", "xhigh"] = (
        "minimal"
    )
    gemini_report_temperature: float = Field(default=0.0, ge=0, le=2)
    gemini_report_max_tokens: int = Field(default=2000, ge=64)
    # Sumber data live: replay = flow dataset lewat pipeline ASLI; mock = data B1.
    live_source: Literal["mock", "replay"] = "replay"
    # Kosong = otomatis: data/replay/replay_test_sample.csv bila ada, kalau tidak models/golden_test_raw.csv.
    replay_csv: str = ""
    replay_interval_sec: float = Field(default=3.0, gt=0)
    replay_seed: int = 42
    # True = replay mulai dari baris pertama CSV (ID alert/flow tetap berlanjut). False = lanjut dari posisi tersimpan.
    replay_reset_on_start: bool = False
    # Retensi alert yang dipersistenkan (B4.4a). 0 = tanpa batas. Alert yang dirujuk laporan/insiden tidak dihapus.
    alert_retention_days: int = Field(default=7, ge=0)
    alert_max_rows: int = Field(default=20000, ge=0)
    # Folder PDF laporan (di-ignore git lewat Backend/data/*). Metadata ada di tabel `reports`;
    # index.json lama diimpor sekali saat startup lalu diganti nama menjadi index.json.imported.
    reports_dir: str = "data/reports"

    @model_validator(mode="after")
    def _check_secret(self) -> Settings:
        if not self.secret_key:
            if self.app_env == "prod":
                raise ValueError("SECRET_KEY wajib diisi saat APP_ENV=prod")
            # Dev: kunci sementara; sesi login hilang setiap server restart.
            self.secret_key = secrets.token_urlsafe(48)
            logger.warning(
                "SECRET_KEY kosong: memakai kunci acak sementara (hanya dev)"
            )
        if "*" in self.origins:
            raise ValueError("CORS_ORIGINS tidak boleh berisi '*'")
        if self.llm_provider == "ollama":
            parsed = urlparse(self.ollama_base_url)
            if (
                parsed.scheme not in {"http", "https"}
                or (parsed.hostname or "") not in LOCAL_HOSTS
            ):
                # LLM lokal: konteks alert tidak boleh keluar dari mesin ini.
                raise ValueError(
                    "OLLAMA_BASE_URL harus mengarah ke 127.0.0.1 atau localhost"
                )
        return self

    @property
    def origins(self) -> list[str]:
        return [
            o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()
        ]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip()) and bool(self.gemini_model.strip())

    @property
    def assistant_block_reason(self) -> str | None:
        """None = asisten AI aktif; selain itu alasan fallback template ('disabled' | 'not_configured')."""
        if self.llm_provider == "none":
            return "disabled"
        return None if self.llm_configured else "not_configured"

    @property
    def llm_model(self) -> str | None:
        """Nama model provider aktif (None bila provider none / belum diisi)."""
        name = {"ollama": self.ollama_model, "gemini": self.gemini_model}.get(
            self.llm_provider, ""
        )
        return name.strip() or None

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "gemini":
            return self.gemini_configured
        return self.llm_provider == "ollama" and self.llm_model is not None

    @property
    def llm_fingerprint(self) -> tuple[object, ...]:
        """Perubahan nilai ini membuat provider dibuat ulang (cache provider di app.state)."""
        return (
            self.llm_provider,
            self.ollama_base_url,
            self.ollama_model,
            self.ollama_num_ctx,
            self.ollama_think,
            self.ollama_keep_alive,
            self.ollama_timeout_sec,
            self.ollama_chat_max_tokens,
            self.ollama_report_max_tokens,
            self.gemini_model,
            self.gemini_timeout_sec,
        )

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"

    @property
    def artifact_path(self) -> Path:
        p = Path(self.artifact_dir)
        return p if p.is_absolute() else BACKEND_DIR / p

    @property
    def reports_path(self) -> Path:
        p = Path(self.reports_dir)
        return p if p.is_absolute() else BACKEND_DIR / p

    @property
    def self_origins(self) -> list[str]:
        """Alamat backend sendiri (untuk Swagger /docs), hanya dipakai saat dev."""
        return [f"http://localhost:{self.port}", f"http://127.0.0.1:{self.port}"]

    @property
    def sqlalchemy_url(self) -> str:
        """URL sqlite relatif diubah menjadi relatif terhadap folder Backend."""
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and not self.database_url.startswith(
            prefix + "/"
        ):
            rel = self.database_url[len(prefix) :]
            if rel and rel != ":memory:" and not Path(rel).is_absolute():
                return prefix + (BACKEND_DIR / rel).as_posix()
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
