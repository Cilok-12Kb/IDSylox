"""Kartu keandalan model (deterministik, dibangun SERVER dari metrik artefak + konteks alert). Tanpa LLM."""

from __future__ import annotations

from typing import Any

Json = dict[str, Any]
LOW_CONFIDENCE = 0.70
WEAK_METRIC = 0.50
SMALL_SUPPORT = 100


def build_reliability(ctx: Json) -> Json:
    """Kembalikan {metrics, confidence, flags[{code, level, params}]}.

    `params` (angka/nama) dipakai untuk memformat pesan sesuai bahasa saat render; kartu sendiri bebas bahasa.
    """
    pred = ctx["prediction"]
    perf = ctx.get("modelPerformanceForPredictedClass") or None
    cls, conf = pred["class"], float(pred["confidence"])
    flags: list[Json] = []
    if conf < LOW_CONFIDENCE:
        flags.append(
            {
                "code": "low_confidence",
                "level": "warn",
                "params": {"confidence": f"{conf:.2f}"},
            }
        )
    if perf:
        if perf["precision"] < WEAK_METRIC or perf["recall"] < WEAK_METRIC:
            flags.append(
                {
                    "code": "weak_class",
                    "level": "warn",
                    "params": {
                        "cls": cls,
                        "precision": f"{perf['precision']:.2f}",
                        "recall": f"{perf['recall']:.2f}",
                    },
                }
            )
        if perf.get("mostConfusedWith"):
            flags.append(
                {
                    "code": "confused",
                    "level": "info",
                    "params": {"cls": cls, "other": perf["mostConfusedWith"]},
                }
            )
        if perf["support"] < SMALL_SUPPORT:
            flags.append(
                {
                    "code": "small_support",
                    "level": "warn",
                    "params": {"cls": cls, "support": perf["support"]},
                }
            )
    warnings = ctx.get("pipelineWarnings") or []
    if warnings:
        flags.append(
            {
                "code": "pipeline_warnings",
                "level": "warn",
                "params": {"n": len(warnings)},
            }
        )
    lim = ctx.get("knownModelLimitations") or {}
    tops = [
        c["feature"]
        for c in ((ctx.get("heuristicContributions") or {}).get("topNumeric") or [])
    ]
    if lim.get("note") and any("TTL" in f for f in tops):
        flags.append({"code": "ttl", "level": "info", "params": {}})
    if ctx.get("displayFieldsSynthetic"):
        flags.append({"code": "synthetic", "level": "info", "params": {}})
    if ctx.get("modelMismatch"):
        flags.append({"code": "model_mismatch", "level": "warn", "params": {}})
    return {
        "metrics": perf,
        "confidence": conf,
        "flags": flags,
        "lowReliability": any(
            f["code"] in {"low_confidence", "weak_class"} for f in flags
        ),
    }
