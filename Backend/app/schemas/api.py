"""Skema request/response (camelCase, identik dengan Frontend/src/types)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AlertStatus = Literal["new", "investigating", "resolved", "false_positive"]
IncidentStatus = Literal["open", "investigating", "mitigated", "closed"]
Severity = Literal["critical", "high", "medium", "low"]


class LoginBody(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=256)
    remember: bool = False


class UserOut(BaseModel):
    id: str
    name: str
    email: str


class AlertPatch(BaseModel):
    status: AlertStatus


class IncidentPatch(BaseModel):
    status: IncidentStatus


class IncidentCreate(BaseModel):
    alertId: str
    report: str | None = Field(default=None, max_length=50_000)
    # True: server membuat laporan terstruktur lewat Gemini (fallback template bila AI tidak tersedia).
    generate: bool = False


class AssistantRequest(BaseModel):
    alertId: str | None = None
    message: str = Field(min_length=1, max_length=4000)
    # Mode jawaban dari quick action UI (bukan ditebak dari teks): explain | mitigate | false_positive | free.
    intent: Literal["explain", "mitigate", "false_positive", "free"] = "free"
    # True = abaikan cache jawaban (tombol Regenerate).
    regenerate: bool = False
    # Bahasa UI untuk jawaban/template fallback/kunci cache. Nilai lain -> 422 (pesan tanpa echo nilai).
    language: Literal["en", "id"] = "en"
    # Diterima demi kompatibilitas kontrak, tetapi DIABAIKAN: riwayat otoritatif ada di server.
    history: list[dict[str, str]] | None = Field(default=None, max_length=50)


class NotificationPrefs(BaseModel):
    critical: bool
    high: bool
    push: bool
    emailDigest: bool


class SettingsUpdate(BaseModel):
    """Semua field opsional. `geminiApiKey` write-only dan diabaikan di B1 (key hanya dari env)."""

    model_config = ConfigDict(extra="forbid")

    monitoredInterface: str | None = None
    confidenceThreshold: float | None = Field(default=None, ge=0, le=1)
    notifications: NotificationPrefs | None = None
    theme: Literal["dark", "light", "system"] | None = None
    geminiApiKey: str | None = Field(default=None, max_length=512)
