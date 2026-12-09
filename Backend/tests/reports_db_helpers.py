"""Helper test laporan DB (B4.1): fixture env, entri index.json, builder PDF palsu."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Report

Json = dict[str, Any]
SHA = "a" * 64


def sf_of(engine: Engine) -> Callable[[], Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def entry(n: int, **over: Any) -> Json:
    e: Json = {
        "alertId": "alert-0126",
        "createdBy": "Lab Analyst",
        "provider": "ollama",
        "model": "qwen",
        "aiGenerated": True,
        "fallbackReason": None,
        "severity": "medium",
        "predictedClass": "Fuzzers",
        "language": "id",
        "reportId": f"rpt-{n:012x}",
        "incidentId": "INC-0001",
        "version": n,
        "createdAt": f"2026-12-08T06:0{n}:16Z",
        "sha256": SHA,
        "sizeBytes": 100 + n,
        "file": f"INC-0001_v{n}_2026120806031{n}.pdf",
    }
    e.update(over)
    return e


def fields(**over: Any) -> Json:
    f: Json = {
        "alertId": "alert-1",
        "createdBy": "Tester",
        "provider": None,
        "model": None,
        "aiGenerated": False,
        "fallbackReason": "disabled",
        "severity": "high",
        "predictedClass": "DoS",
        "language": "en",
    }
    f.update(over)
    return f


def builder(
    marker: bytes = b"%PDF-x",
) -> Callable[[int, datetime], tuple[bytes, Json]]:
    return lambda version, _now: (marker + str(version).encode(), fields())


def write_index(root: Path, items: list[object]) -> Path:
    p = root / "index.json"
    p.write_text(json.dumps(items), encoding="utf-8")
    return p


def count(engine: Engine) -> int:
    with sf_of(engine)() as s:
        return int(s.scalar(select(func.count()).select_from(Report)) or 0)
