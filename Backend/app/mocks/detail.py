"""Detail alert mock (port dari Frontend/src/mocks/alertDetail.ts)."""

from __future__ import annotations

import random
import re
from typing import TYPE_CHECKING, Any

from app.mocks import lab

if TYPE_CHECKING:
    from app.mocks.store import MockStore

Json = dict[str, Any]
_ONE_HOT = re.compile(r"_[0-9.]+$")


def build_alert_detail(
    s: MockStore, alert_id: str, feature_names: list[str]
) -> Json | None:
    """`feature_names` = urutan fitur sesuai pixelMap frontend (feature_ranking.csv)."""
    alert = next((a for a in s.alerts if a["id"] == alert_id), None)
    flow = alert and next((f for f in s.flows if f["id"] == alert["flowId"]), None)
    if not alert or not flow:
        return None
    digits = int("".join(ch for ch in alert["id"] if ch.isdigit()) or 0)
    r = random.Random(digits * 7919 + 13)
    tcp_flags = (
        [2, 18, 24, 27, 219][int(r.random() * 5)] if flow["protocol"] == "TCP" else 0
    )
    known: dict[str, Any] = {
        "IN_BYTES": flow["inBytes"],
        "OUT_BYTES": flow["outBytes"],
        "IN_PKTS": flow["inPkts"],
        "OUT_PKTS": flow["outPkts"],
        "FLOW_DURATION_MILLISECONDS": flow["durationMs"],
        "L4_SRC_PORT": flow["srcPort"],
        "L4_DST_PORT": flow["dstPort"],
        "PROTOCOL": {"TCP": 6, "UDP": 17}.get(flow["protocol"], 1),
        "L7_PROTO": flow["l7Proto"],
        "TCP_FLAGS": tcp_flags,
    }
    features = [
        {
            "name": n,
            "value": known[n]
            if n in known
            else round(r.random() * lab.RAW_FEATURE_RANGE.get(n, 100)),
        }
        for n in lab.RAW_FEATURES
    ]
    conf = alert["confidence"]
    rest = [c for c in s.class_names if c != alert["attackClass"]]
    w = [r.random() ** 2 for _ in rest]
    total = sum(w)
    probs = {c: 0.0 for c in s.class_names}
    probs[alert["attackClass"]] = conf
    for c, wi in zip(rest, w, strict=True):
        probs[c] = (1 - conf) * wi / total
    values = [
        (
            (1 if r.random() < 0.12 else 0)
            if _ONE_HOT.search(n)
            else round(r.random() ** 1.5 * 1000) / 1000
        )
        for n in feature_names
    ]
    return {
        "alert": alert,
        "flow": flow,
        "features": features,
        "related": [
            f for f in s.flows if f["srcIp"] == flow["srcIp"] and f["id"] != flow["id"]
        ][:12],
        "prediction": {
            "flowId": flow["id"],
            "predictedClass": alert["attackClass"],
            "confidence": conf,
            "probabilities": probs,
        },
        "featureValues": values,
        "classNames": s.class_names,
    }
