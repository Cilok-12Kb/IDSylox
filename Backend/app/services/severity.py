"""Severity alert dari app/core/severity_rules.json (docs/PIPELINE.md §7). Aturan pertama yang cocok dipakai."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

RULES_PATH = Path(__file__).resolve().parents[1] / "core" / "severity_rules.json"
NO_ALERT = "none"


@lru_cache
def load_rules() -> dict[str, Any]:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def severity_for(predicted_class: str, confidence: float) -> str:
    """`"none"` untuk Benign (tidak ada alert); selain itu critical|high|medium|low."""
    cfg = load_rules()
    if predicted_class == cfg["benign_class"]:
        return NO_ALERT
    for rule in cfg["rules"]:
        classes = rule["classes"]
        if classes != "*" and predicted_class not in classes:
            continue
        if confidence < rule.get("min_confidence", float("-inf")):
            continue
        if confidence >= rule.get("max_confidence_exclusive", float("inf")):
            continue
        return str(rule["severity"])
    return "low"
