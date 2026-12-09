"""Skema laporan insiden. `LLMReport` = yang diminta dari Gemini (response schema); `IncidentReport` = hasil akhir.

Timeline, severity, dan analystNotes TIDAK ada di skema LLM: ditentukan server (data nyata / severity alert).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EvidenceSource = Literal[
    "prediction", "flow", "heuristic", "model_metrics", "pipeline_warning"
]
Severity = Literal["low", "medium", "high", "critical"]


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1, max_length=600)
    source: EvidenceSource


class RecommendedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order: int
    action: str = Field(min_length=1, max_length=600)
    labEnvironment: bool
    rationale: str = Field(min_length=1, max_length=600)


class LLMReport(BaseModel):
    """Skema keluaran Gemini (response_schema)."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=1500)
    affectedHosts: list[str] = Field(max_length=10)
    evidence: list[EvidenceItem] = Field(min_length=1, max_length=12)
    recommendedActions: list[RecommendedAction] = Field(min_length=1, max_length=10)
    modelLimitations: str = Field(min_length=1, max_length=1500)


class TimelineEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    time: str
    event: str


class IncidentReport(BaseModel):
    """Laporan akhir yang disimpan/ditampilkan. Divalidasi ulang di server."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1)
    severity: Severity
    timeline: list[TimelineEntry]
    affectedHosts: list[str]
    evidence: list[EvidenceItem]
    recommendedActions: list[RecommendedAction]
    modelLimitations: str = Field(min_length=1)
    analystNotes: str = ""
