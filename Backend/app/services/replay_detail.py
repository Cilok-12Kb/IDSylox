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
    alert = next((a for a in s.alerts if a["id"] == alert_id), None)
    flow = alert and next((f for f in s.flows if f["id"] == alert["flowId"]), None)
    ex = flow and s.extras.get(flow["id"])
    if not alert or not flow or not ex:
        return None
    art = s.art
    return {
        "alert": alert,
        "flow": flow,
        "features": [
            {"name": c, "value": num(ex.raw[c], art.raw_dtypes[c] == "int64")}
            for c in art.raw_columns
        ],
        "related": [
            f for f in s.flows if f["srcIp"] == flow["srcIp"] and f["id"] != flow["id"]
        ][:12],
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
        "source": "replay",
        "explanation": pipeline.explain_heuristic(ex.features),
    }
