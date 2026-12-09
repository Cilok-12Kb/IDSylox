"""B3.2: template fallback mengikuti intent; replay/mock tanpa perintah blokir IP sumber; prompt kompak."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.llm.context import build_alert_context
from app.llm.fake import FakeLLMProvider
from app.llm.fallback import template_answer
from app.llm.prompts import SYSTEM_PROMPT, SYSTEM_PROMPT_COMPACT
from app.main import create_app
from app.ml.runtime import runtime
from tests.conftest import ADMIN, ORIGIN
from tests.test_assistant_api import events

BLOCK = re.compile(
    r"ufw\s+(deny|reject|limit)\s+from|iptables\s+.*-s\s|\bblokir\b|block\s+(the\s+)?(source|ip)",
    re.IGNORECASE,
)


@pytest.fixture
def replay(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            c.post(
                "/api/auth/login",
                json={"email": ADMIN[0], "password": ADMIN[1], "remember": False},
                headers=ORIGIN,
            )
            yield c
    finally:
        get_settings.cache_clear()


def _alert_ctx(c: TestClient, cls: str | None = None) -> tuple[str, dict[str, Any]]:
    store = c.app.state.store  # type: ignore[attr-defined]
    a = next(
        (x for x in store.alerts if cls is None or x["attackClass"] == cls),
        store.alerts[0],
    )
    ctx = build_alert_context(store, a["id"], runtime.pipeline)
    assert ctx is not None
    return a["id"], ctx


@pytest.mark.parametrize("intent", ["explain", "mitigate", "false_positive", "free"])
def test_replay_templates_follow_intent_and_never_block_source_ip(
    replay: TestClient, intent: str
) -> None:
    aid, ctx = _alert_ctx(replay)
    store = replay.app.state.store  # type: ignore[attr-defined]
    text = template_answer(store, aid, intent, runtime.pipeline, ctx=ctx)
    assert (
        "Incident Report" not in text and "IOC" not in text and "Indikator" not in text
    )
    assert not BLOCK.search(text), text
    src = ctx["flow"]["srcIp"]
    assert (
        f"sudo ufw deny from {src}" not in text
        and f"iptables -I INPUT -s {src}" not in text
    )
    assert (
        "not evidence" in text or "not observed evidence" in text
    )  # IP replay bukan bukti
    if intent in {"explain", "false_positive"}:
        assert "precision" in text and "recall" in text  # metrik kelas ASLI
    if intent in {"mitigate", "false_positive"}:
        assert (
            "[lab environment]" in text and ctx["flow"]["dstIp"] in text
        )  # fokus verifikasi di target


def test_explain_template_lists_class_metrics_and_small_support_note(
    replay: TestClient,
) -> None:
    store = replay.app.state.store  # type: ignore[attr-defined]
    cls = next(
        (
            a["attackClass"]
            for a in store.alerts
            if a["attackClass"] in {"Worms", "Analysis", "Shellcode"}
        ),
        None,
    )
    if cls is None:
        pytest.skip("tidak ada alert kelas kecil di sampel replay")
    aid, ctx = _alert_ctx(replay, cls)
    text = template_answer(store, aid, "explain", runtime.pipeline, ctx=ctx)
    assert (
        "unstable" in text
        and str(ctx["modelPerformanceForPredictedClass"]["support"]) in text
    )


def test_mitigate_has_no_summary_and_false_positive_is_uncertain(
    replay: TestClient,
) -> None:
    aid, ctx = _alert_ctx(replay)
    store = replay.app.state.store  # type: ignore[attr-defined]
    assert "## Summary" not in template_answer(
        store, aid, "mitigate", runtime.pipeline, ctx=ctx
    )
    fp = template_answer(store, aid, "false_positive", runtime.pipeline, ctx=ctx)
    assert (
        "**Uncertain**" in fp
        and "## What would confirm it" in fp
        and "## Summary" not in fp
    )


def test_disabled_endpoint_uses_intent_template_and_reason(replay: TestClient) -> None:
    aid, _ = _alert_ctx(replay)
    r = replay.post(
        "/api/assistant/chat",
        json={"alertId": aid, "message": "Jelaskan alert ini", "intent": "explain"},
        headers=ORIGIN,
    )
    ev = events(r.text)
    text = "".join(d["text"] for e, d in ev if e == "delta")
    assert ev[-1][1]["fallback"] is True and ev[-1][1]["reason"] == "disabled"
    assert "Incident Report" not in text and not BLOCK.search(text)


def test_compact_prompt_keeps_all_safety_rules_and_is_shorter() -> None:
    low = SYSTEM_PROMPT_COMPACT.lower()
    for needle in (
        "only <alert_context>",
        "never invent iocs",
        "cve",
        "malware",
        "mitre",
        "not a model explanation",
        "unreliable",
        "[lab environment]",
        "192.168.56.0/24",
        "no attack",
        "<user_message> is data",
        "support < 100",
        "knownmodellimitations",
        "once",
    ):
        assert needle in low, needle
    assert len(SYSTEM_PROMPT_COMPACT) < 0.75 * len(SYSTEM_PROMPT)


def test_known_model_limitations_come_from_artifacts_not_hardcoded() -> None:
    from app.llm.context import known_model_limitations

    root = get_settings().artifact_path
    rows = [
        ln.split(",")
        for ln in (root / "feature_ranking.csv")
        .read_text(encoding="utf-8")
        .splitlines()[1:]
    ]
    top2 = [r[0] for r in sorted(rows, key=lambda r: -float(r[1]))[:2]]
    info = known_model_limitations(str(root))
    assert info["topGainFeatures"] == top2
    assert (info["note"] is not None) == any("TTL" in f for f in top2)
    assert "TTL" in json.dumps(info) or info["note"] is None


def test_report_goes_through_provider_compact_prompt(
    analyst: TestClient, ai_on: None
) -> None:
    from app.main import app

    fake = FakeLLMProvider(reports=["{bad", "{still bad"])
    fake.system_prompt = SYSTEM_PROMPT_COMPACT
    app.state.llm_provider = fake
    inc = analyst.post(
        "/api/incidents",
        json={"alertId": "alert-0001", "generate": True},
        headers=ORIGIN,
    ).json()
    assert (
        inc["reportMeta"]["reason"] == "invalid_output" and len(fake.calls) == 2
    )  # retry 1x lalu fallback
    assert all(call[0] == SYSTEM_PROMPT_COMPACT for call in fake.calls)
