"""AlertDetail untuk flow hasil prediksi ASLI (mode replay)."""

from __future__ import annotations

from typing import Any

from app.ml.pipeline import InferencePipeline
from app.services.replay_store import ReplayStore, num

Json = dict[str, Any]


def build_replay_alert_detail(
    s: ReplayStore, alert_id: str, pipeline: InferencePipeline
) -> Json | None:
    """Probabilitas + classNames asli, vektor 736 fitur asli, ground truth, warnings, heuristik."""
    alert = s.find_alert(alert_id)
    flow = alert and s.find_flow(alert["flowId"])
    ex = flow and s.extra_for(flow["id"])
    if not alert or not flow or not ex:
        return None
    art = s.art
    mismatch = bool(
        ex.model_sha256 and s.model_sha256 and ex.model_sha256 != s.model_sha256
    )
    return {
        "alert": alert,
        "flow": flow,
        "features": [
            {"name": c, "value": num(ex.raw[c], art.raw_dtypes[c] == "int64")}
            for c in art.raw_columns
        ],
        "related": s.related_flows(flow),
        "prediction": {
            "flowId": flow["id"],
            "predictedClass": flow["predictedClass"],
            "confidence": flow["confidence"],
            "probabilities": dict(zip(art.class_names, ex.probabilities, strict=True)),
        },
        # Urutan = feature_order model (BUKAN urutan pixelMap); frontend memetakan lewat nama + hash.
        "featureVector": [float(v) for v in ex.features],
        "featureOrderHash": art.feature_hash,
        "classNames": list(art.class_names),
        "groundTruth": ex.ground_truth,
        "warnings": ex.warnings,
        "modelMismatch": mismatch,
        "source": "replay",
        "explanation": pipeline.explain_heuristic(ex.features),
    }
