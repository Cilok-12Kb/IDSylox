"""Bangun AlertSnapshot dari store (replay/mock) + konteks. Ground truth diambil HANYA untuk bagian evaluasi PDF."""

from __future__ import annotations

from typing import Any

from app.llm.context import build_alert_context
from app.reports.flowimage import load_image_spec, render_alert_image
from app.reports.model import AlertSnapshot, ImageSpec
from app.reports.reliability import build_reliability

Json = dict[str, Any]


def build_snapshot(
    store: Any, alert_id: str, pipeline: Any = None, ctx: Json | None = None
) -> AlertSnapshot | None:
    """None bila alert tidak ada. `ctx` (konteks LLM, tanpa ground truth) dipakai ulang bila sudah dibangun."""
    alert = next((a for a in store.alerts if a["id"] == alert_id), None)
    flow = alert and next((f for f in store.flows if f["id"] == alert["flowId"]), None)
    if alert is None or flow is None:
        return None
    ctx = ctx or build_alert_context(store, alert_id, pipeline)
    if ctx is None:
        return None
    extra = (getattr(store, "extras", None) or {}).get(flow["id"])
    art = getattr(store, "art", None)
    image, spec, truth = None, ImageSpec(), None
    if extra is not None and art is not None:
        image = render_alert_image(
            extra.features, art
        )  # pipeline backend: pixel_source_index + LUT
        spec = load_image_spec(str(art.root))
        truth = extra.ground_truth  # dibaca dari store, TIDAK dari konteks LLM
    top3 = [(t["class"], float(t["p"])) for t in (ctx["prediction"].get("top3") or [])]
    return AlertSnapshot(
        alert_id=alert["id"],
        timestamp=str(alert["timestamp"]),
        status=str(alert.get("status", "new")),
        predicted_class=ctx["prediction"]["class"],
        confidence=float(ctx["prediction"]["confidence"]),
        severity=str(alert["severity"]),
        top3=top3,
        flow=dict(ctx["flow"]),
        data_source=str(ctx["dataSource"]),
        reliability=build_reliability(ctx),
        pipeline_warnings=list(ctx.get("pipelineWarnings") or []),
        image=image,
        image_spec=spec,
        ground_truth=truth,
    )
