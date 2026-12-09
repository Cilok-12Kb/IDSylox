"""Skema /api/predict. Field RawFlow dibangun dari preprocessing_config.json (bukan di-hardcode)."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, create_model

from app.ml import artifacts as art

MAX_BATCH = 1024
Finite = Annotated[float, Field(allow_inf_nan=False)]


def _build_raw_flow() -> type[BaseModel]:
    cfg = art.read_json("preprocessing_config.json")
    nullable = set(
        cfg["imputation_median_values"]
    )  # kolom yang diimputasi saat training: null -> NaN -> median
    fields: dict[str, Any] = {}
    for col in cfg["raw_feature_columns"]:
        fields[col] = (Finite | None, ...) if col in nullable else (Finite, ...)
    for col in cfg["dropped_columns"]:
        if col.startswith(("IPV4", "FLOW_")):  # hanya tampilan, TIDAK masuk model
            fields[col] = (str | int | float | None, None)
    return create_model("RawFlow", __config__=ConfigDict(extra="ignore"), **fields)


RawFlow = _build_raw_flow()


class PredictRequest(BaseModel):
    flows: list[RawFlow] = Field(min_length=1, max_length=MAX_BATCH)  # type: ignore[valid-type]


class PredictResult(BaseModel):
    predictedClass: str
    confidence: float
    probabilities: list[float]  # urutan = classNames
    severity: str  # critical|high|medium|low, atau "none" untuk Benign
    warnings: list[str]


class PredictResponse(BaseModel):
    classNames: list[str]
    results: list[PredictResult]


class FeatureOrderResponse(BaseModel):
    featureOrder: list[str]
    hash: str
