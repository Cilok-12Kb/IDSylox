"""Konteks alert ringkas untuk LLM. Dibangun dari WHITELIST field: groundTruth TIDAK PERNAH ikut.

Tidak mengimpor joblib/scikit-learn. Median training = preprocessing robust_scaler.center (dari JSON).
"""

from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from typing import Any, Protocol

from app.llm.sanitizer import clean_json
from app.mocks.lab import LAB
from app.services.replay_store import num

logger = logging.getLogger("idsylox.llm.context")
Json = dict[str, Any]

HEURISTIC_LABEL = "heuristic, not a model explanation"
SYNTHETIC_NOTE = (
    "IP addresses and timestamps are display values assigned by IDSylox replay, "
    "not observed evidence"
)
LAB_HOSTS: list[Json] = [
    {"ip": LAB["windows"], "role": "IDSylox server (Windows host)"},
    {"ip": LAB["ubuntu"], "role": "Target, Ubuntu Server (future sensor)"},
    {"ip": LAB["kali"], "role": "Attacker, Kali Linux"},
    {"ip": "192.168.56.110-119", "role": "Simulated replay clients"},
]
LAB_BLOCK: Json = {
    "network": "192.168.56.0/24 (host-only)",
    "note": "Roles are lab configuration, not evidence of malicious activity.",
    "hosts": LAB_HOSTS,
}


class StoreLike(Protocol):
    alerts: list[Json]
    flows: list[Json]
    class_names: list[str]

    def find_alert(self, alert_id: str) -> Json | None: ...

    def find_flow(self, flow_id: str) -> Json | None: ...

    def extra_for(self, flow_id: str) -> Any: ...


class PipelineLike(Protocol):
    def explain_heuristic(self, features: Any) -> Json: ...


@lru_cache
def _class_tables(
    root: str,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    from app.ml.artifacts import read_csv

    per = {r["class"]: r for r in read_csv("per_class_metrics_test_multiclass.csv")}
    diag = {r["kelas"]: r for r in read_csv("diagnosis_per_attack_class.csv")}
    return per, diag


def class_performance(cls: str) -> Json | None:
    """Metrik test per kelas dari artefak (precision, recall, F1, PR-AUC, kelas paling sering tertukar)."""
    from app.ml.artifacts import artifact_dir

    per, diag = _class_tables(str(artifact_dir()))
    row = per.get(cls)
    if row is None:
        return None
    d = diag.get(cls)
    confused = d["paling sering tertukar dg"] if d else None
    return {
        "class": cls,
        "support": int(row["support"]),
        "precision": round(float(row["precision"]), 4),
        "recall": round(float(row["recall"]), 4),
        "f1": round(float(row["f1"]), 4),
        "prAuc": round(float(row["pr_auc"]), 4),
        "mostConfusedWith": None if confused in (None, "-", "") else confused,
        "correctPct": float(d["benar (%)"]) if d else None,
        "misclassifiedAsOtherAttackPct": float(d["salah ke serangan lain (%)"])
        if d
        else None,
        "source": "test set, per_class_metrics_test_multiclass.csv + diagnosis_per_attack_class.csv",
    }


def _flow_block(flow: Json) -> Json:
    keys = (
        "srcIp",
        "srcPort",
        "dstIp",
        "dstPort",
        "protocol",
        "inBytes",
        "outBytes",
        "inPkts",
        "outPkts",
        "durationMs",
    )
    return {k: flow.get(k) for k in keys}


def _heuristic(extra: Any, art: Any, pipeline: PipelineLike) -> Json:
    """8 kontribusi teratas: nama, nilai MENTAH, median training (robust_scaler.center)."""
    expl = pipeline.explain_heuristic(extra.features)
    center = {c: float(art.scaler_center[i]) for i, c in enumerate(art.numeric_columns)}
    top: list[Json] = []
    for c in expl["topContributions"]:
        name = c["feature"]
        raw = (
            num(extra.raw[name], art.raw_dtypes[name] == "int64")
            if name in extra.raw
            else None
        )
        top.append(
            {"feature": name, "rawValue": raw, "trainingMedian": center.get(name)}
        )
    return {
        "label": HEURISTIC_LABEL,
        "topNumeric": top,
        "activeCategorical": list(expl["activeCategorical"]),
    }


TTL_LIMITATION = (
    "Top-gain features of this model are TTL-based. TTL values are strongly shaped by the dataset's "
    "testbed configuration and may not hold on other networks, so TTL alone is weak evidence."
)


@lru_cache
def known_model_limitations(root: str) -> Json:
    """2 fitur teratas menurut gain di feature_ranking.csv (dibaca dari artefak, BUKAN hardcode)."""
    from app.ml.artifacts import read_csv

    rows = sorted(
        read_csv("feature_ranking.csv"),
        key=lambda r: float(r["importance_gain"]),
        reverse=True,
    )
    top = [r["feature_name"] for r in rows[:2]]
    return {
        "topGainFeatures": top,
        "note": TTL_LIMITATION if any("TTL" in f for f in top) else None,
    }


def model_limitations() -> Json:
    from app.ml.artifacts import artifact_dir

    return known_model_limitations(str(artifact_dir()))


def prune_context(ctx: Json, level: int) -> Json:
    """Kurangi konteks berurutan: 1 = heuristik 8->5, 2 = top-3 -> top-2. Mengembalikan salinan."""
    out: Json = json.loads(json.dumps(ctx))
    if level >= 1 and out.get("heuristicContributions"):
        out["heuristicContributions"]["topNumeric"] = out["heuristicContributions"][
            "topNumeric"
        ][:5]
    if level >= 2 and out["prediction"].get("top3"):
        out["prediction"]["top3"] = out["prediction"]["top3"][:2]
    return out


_RANGE = re.compile(r"^((?:\d{1,3}\.){3})(\d{1,3})-(\d{1,3})$")


def expand_ip_entry(entry: str) -> set[str]:
    """'192.168.56.110-119' -> 10 IP tunggal; entri IP biasa dikembalikan apa adanya."""
    m = _RANGE.match(entry)
    if not m:
        return {entry}
    lo, hi = int(m.group(2)), int(m.group(3))
    return (
        {f"{m.group(1)}{n}" for n in range(lo, hi + 1)}
        if 0 <= lo <= hi <= 255
        else set()
    )


def allowed_ips(context: Json) -> set[str]:
    """IP yang boleh muncul di jawaban: host lab (rentang pool diperluas) + IP flow di konteks."""
    ips: set[str] = set()
    for h in context["lab"]["hosts"]:
        ips |= expand_ip_entry(h["ip"])
    flow = context.get("flow") or {}
    ips.update(str(flow[k]) for k in ("srcIp", "dstIp") if flow.get(k))
    return ips


def build_alert_context(
    store: StoreLike, alert_id: str, pipeline: PipelineLike | None = None
) -> Json | None:
    """None bila alert tidak ada. Store replay -> data asli; store mock -> hanya field yang ada."""
    alert = store.find_alert(alert_id)
    flow = alert and store.find_flow(alert["flowId"])
    if alert is None or flow is None:
        return None
    extra = store.extra_for(flow["id"])
    art = getattr(store, "art", None)
    source = "replay" if extra is not None else "mock"
    if flow.get("source") == "sensor":
        source = "sensor"

    ctx: Json = {
        "dataSource": source,
        "alert": {
            "id": alert["id"],
            "timestamp": alert["timestamp"],
            "severity": alert["severity"],
        },
        "prediction": {
            "class": alert["attackClass"],
            "confidence": round(float(alert["confidence"]), 4),
            "top3": None,
        },
        "flow": _flow_block(flow),
        "pipelineWarnings": [],
        "heuristicContributions": None,
        "modelPerformanceForPredictedClass": class_performance(alert["attackClass"]),
        "knownModelLimitations": model_limitations(),
        "lab": LAB_BLOCK,
    }
    if source != "sensor":
        ctx["displayFieldsSynthetic"] = True
        ctx["syntheticNote"] = SYNTHETIC_NOTE
    if extra is not None and art is not None:
        pairs = sorted(
            zip(art.class_names, extra.probabilities, strict=True), key=lambda p: -p[1]
        )[:3]
        ctx["prediction"]["top3"] = [
            {"class": c, "p": round(float(p), 4)} for c, p in pairs
        ]
        ctx["pipelineWarnings"] = list(extra.warnings)
        stored_sha = getattr(extra, "model_sha256", None)
        active_sha = getattr(store, "model_sha256", None)
        if stored_sha and active_sha and stored_sha != active_sha:
            ctx["modelMismatch"] = (
                True  # alert disimpan oleh versi model lain; fitur dihitung ulang
            )
        if pipeline is not None:
            ctx["heuristicContributions"] = _heuristic(extra, art, pipeline)
    return clean_json(ctx)  # type: ignore[no-any-return]
