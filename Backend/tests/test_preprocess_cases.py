"""Kasus khusus preprocess (inf/NaN, kategori tak dikenal, dtype, negatif) dan aturan severity."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import pytest

from app.ml.artifacts import (
    PipelineArtifacts,
    feature_order_hash,
    load_pipeline_artifacts,
)
from app.ml.preprocess import PipelineInputError, preprocess
from app.services.severity import severity_for


@pytest.fixture(scope="module")
def art() -> PipelineArtifacts:
    return load_pipeline_artifacts()


@pytest.fixture(scope="module")
def rows(art: PipelineArtifacts) -> list[dict[str, object]]:
    return pd.read_csv(art.root / "golden_test_raw.csv").head(5).to_dict("records")


def _one(rows: list[dict[str, object]], **over: object) -> list[dict[str, object]]:
    r = dict(rows[0])
    r.update(over)
    return [r]


def test_inf_nan_imputed_with_training_medians(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    col = "SRC_TO_DST_SECOND_BYTES"
    base, _ = preprocess(_one(rows, **{col: art.imputation_median[col]}), art)
    for bad in (float("inf"), float("-inf"), float("nan"), None):
        x, warnings = preprocess(_one(rows, **{col: bad}), art)
        assert np.array_equal(x, base), bad
        assert warnings == [[]]  # kolom imputation_median_values: tanpa warning


def test_fallback_median_warns(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    base, _ = preprocess(_one(rows, IN_BYTES=art.fallback_median["IN_BYTES"]), art)
    x, warnings = preprocess(_one(rows, IN_BYTES=float("inf")), art)
    assert np.array_equal(x, base)
    assert warnings == [["fallback_median:IN_BYTES"]]


def test_unknown_category_warns_and_zeroes_group(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    x, warnings = preprocess(_one(rows, PROTOCOL=250_000), art)
    assert warnings == [["unknown_category:PROTOCOL=250000"]]
    cols = [i for i, n in enumerate(art.feature_order) if n.startswith("PROTOCOL_")]
    assert x[0, cols].sum() == 0
    _, w2 = preprocess(_one(rows, L7_PROTO=999.5), art)
    assert w2 == [["unknown_category:L7_PROTO=999.5"]]


def test_l7_proto_int_equals_float(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    a, wa = preprocess(_one(rows, L7_PROTO=11), art)
    b, wb = preprocess(_one(rows, L7_PROTO=11.0), art)
    assert np.array_equal(a, b) and wa == wb == [[]]
    assert a[0, art.feature_order.index("L7_PROTO_11.0")] == 1.0


def test_negative_numeric_is_clipped_not_rejected(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    x, _ = preprocess(_one(rows, IN_BYTES=-5), art)
    assert 0.0 <= x[0, art.feature_order.index("IN_BYTES")] <= 1.0


def test_fractional_int_column_rejected(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    with pytest.raises(PipelineInputError) as exc:
        preprocess(_one(rows, IN_BYTES=12.5), art)
    assert (
        exc.value.errors[0]["column"] == "IN_BYTES"
        and exc.value.errors[0]["value"] == 12.5
    )


def test_missing_column_and_bad_type_rejected(
    art: PipelineArtifacts, rows: list[dict[str, object]]
) -> None:
    r = dict(rows[0])
    del r["IN_BYTES"]
    with pytest.raises(PipelineInputError, match="IN_BYTES"):
        preprocess([r], art)
    with pytest.raises(PipelineInputError):
        preprocess(_one(rows, IN_BYTES="abc"), art)
    with pytest.raises(PipelineInputError):
        preprocess(_one(rows, IN_BYTES=True), art)


def test_feature_order_hash_is_sha256_of_joined_names(art: PipelineArtifacts) -> None:
    expected = hashlib.sha256("\n".join(art.feature_order).encode("utf-8")).hexdigest()
    assert art.feature_hash == feature_order_hash(art.feature_order) == expected
    assert len(art.feature_order) == 736 and len(set(art.feature_order)) == 736


@pytest.mark.parametrize(
    ("cls", "conf", "expected"),
    [
        ("Benign", 0.99, "none"),
        ("Exploits", 0.80, "critical"),
        ("Exploits", 0.79, "high"),
        ("Exploits", 0.4999, "low"),
        ("Backdoor", 0.95, "critical"),
        ("Backdoor", 0.60, "high"),
        ("Shellcode", 0.80, "critical"),
        ("Shellcode", 0.50, "high"),
        ("Worms", 0.90, "critical"),
        ("Worms", 0.70, "high"),
        ("DoS", 0.99, "high"),
        ("Generic", 0.55, "high"),
        ("Reconnaissance", 0.99, "medium"),
        ("Fuzzers", 0.51, "medium"),
        ("Analysis", 0.99, "low"),
        ("DoS", 0.49, "low"),
        ("Reconnaissance", 0.3, "low"),
    ],
)
def test_severity_rules(cls: str, conf: float, expected: str) -> None:
    assert severity_for(cls, conf) == expected
