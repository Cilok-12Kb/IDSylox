"""POST /api/predict dan GET /api/model/feature-order (login). Model inferensi ASLI (bukan mock)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.core.deps import CurrentUser
from app.ml import artifacts as art
from app.ml.preprocess import PipelineInputError
from app.ml.runtime import runtime
from app.schemas.predict import (
    FeatureOrderResponse,
    PredictRequest,
    PredictResponse,
    PredictResult,
)
from app.services.severity import severity_for

router = APIRouter(tags=["model"])


def _issues(exc: PipelineInputError) -> list[dict[str, object]]:
    """Detail 422 bergaya FastAPI: loc menunjuk baris & kolom, nilai ikut disebut."""
    items = exc.errors or [{"error": str(exc)}]
    return [
        {
            "loc": ["body", "flows", e.get("row", 0), e.get("column", "")],
            "msg": f"{e.get('error', 'invalid')}"
            + (f" (nilai {e['value']})" if "value" in e else ""),
            "type": "value_error",
        }
        for e in items[:50]
    ]


@router.post("/predict", response_model=PredictResponse)
async def predict(body: PredictRequest, _: CurrentUser) -> PredictResponse:
    if runtime.status != "ready" or runtime.pipeline is None:
        detail = (
            "Model is loading"
            if runtime.status == "loading"
            else "Model failed to load"
        )
        raise HTTPException(status_code=503, detail=detail)
    rows = [f.model_dump() for f in body.flows]
    try:
        out = await runtime.pipeline.apredict_flows(rows)
    except PipelineInputError as exc:
        raise HTTPException(status_code=422, detail=_issues(exc)) from exc
    return PredictResponse(
        classNames=out.class_names,
        results=[
            PredictResult(
                predictedClass=p.predicted_class,
                confidence=p.confidence,
                probabilities=p.probabilities,
                severity=severity_for(p.predicted_class, p.confidence),
                warnings=p.warnings,
            )
            for p in out.predictions
        ],
    )


@router.get("/model/feature-order", response_model=FeatureOrderResponse)
def feature_order(_: CurrentUser) -> FeatureOrderResponse:
    """Urutan 736 fitur model + SHA-256 (frontend memverifikasi terhadap pixelMap.json)."""
    try:
        a = art.pipeline_artifacts()
    except art.ArtifactError as exc:
        raise HTTPException(
            status_code=503, detail=f"Model artifacts unavailable: {exc}"
        ) from exc
    return FeatureOrderResponse(featureOrder=a.feature_order, hash=a.feature_hash)
