"""B4.3 sentinel: label ground truth unik pada alert replay TIDAK ada di prompt, cache, atau chat_messages."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.llm.context import build_alert_context
from app.llm.fake import FakeLLMProvider
from app.main import create_app
from app.ml.runtime import runtime
from tests.conftest import ADMIN, ORIGIN
from tests.test_assistant_api import events

SENTINEL = "ZZ_GT_SENTINEL_Worms_7f3a"
FAKE_KEY = "test-fake-key-DO-NOT-LEAK-123"


@pytest.fixture
def replay(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("LIVE_SOURCE", "replay")
    monkeypatch.setenv("REPLAY_CSV", "")
    monkeypatch.setenv("REPLAY_INTERVAL_SEC", "50")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("GEMINI_MODEL", "fake-model")
    monkeypatch.setenv("GEMINI_RATE_LIMIT_PER_MIN", "200")
    get_settings.cache_clear()
    app = create_app()
    try:
        with TestClient(app) as c:
            r = c.post(
                "/api/auth/login",
                json={"email": ADMIN[0], "password": ADMIN[1], "remember": False},
                headers=ORIGIN,
            )
            assert r.status_code == 200
            yield c
    finally:
        get_settings.cache_clear()


def _plant(c: TestClient) -> str:
    """Pasang SENTINEL sebagai ground truth di store replay (flow.groundTruth/label + extras)."""
    store = c.app.state.store  # type: ignore[attr-defined]
    alert = store.alerts[0]
    flow = next(f for f in store.flows if f["id"] == alert["flowId"])
    flow["groundTruth"] = flow["label"] = SENTINEL
    store.extras[flow["id"]].ground_truth = SENTINEL
    assert alert["attackClass"] != SENTINEL
    return str(alert["id"])


def _db_dump() -> str:
    with get_engine().connect() as conn:
        rows: list[str] = []
        for table in ("llm_answer_cache", "chat_messages"):
            for row in conn.execute(text(f"SELECT * FROM {table}")):
                rows.append(" ".join(str(v) for v in row))
    return "\n".join(rows)


def test_sentinel_is_only_in_the_alert_detail_and_never_in_prompt_cache_or_chat(
    replay: TestClient,
) -> None:
    aid = _plant(replay)
    fake = FakeLLMProvider(["Jawaban netral tentang alert."])
    replay.app.state.llm_provider = fake  # type: ignore[attr-defined]

    for intent in ("explain", "mitigate", "false_positive", "free"):
        for lang in ("en", "id"):
            body = {
                "alertId": aid,
                "message": f"tolong {intent}",
                "intent": intent,
                "language": lang,
            }
            r = replay.post("/api/assistant/chat", json=body, headers=ORIGIN)
            assert r.status_code == 200 and events(r.text)[-1][0] == "done"
    replay.post(  # satu kali regenerate juga
        "/api/assistant/chat",
        json={"alertId": aid, "message": "x", "intent": "explain", "regenerate": True},
        headers=ORIGIN,
    )

    # 1) prompt: system + semua turn (termasuk riwayat dan konteks)
    assert fake.calls
    prompt_blob = "\n".join(
        s + "".join(t.text for t in turns) for s, turns in fake.calls
    )
    assert SENTINEL not in prompt_blob and "groundtruth" not in prompt_blob.lower()
    assert FAKE_KEY not in prompt_blob

    # 2) konteks yang dibangun server
    store = replay.app.state.store  # type: ignore[attr-defined]
    ctx = build_alert_context(store, aid, runtime.pipeline)
    assert ctx is not None and SENTINEL not in json.dumps(ctx)

    # 3) tabel cache & chat_messages (semua kolom teks)
    dump = _db_dump()
    assert dump.count("Jawaban netral") > 0  # tabelnya memang terisi
    assert SENTINEL not in dump and FAKE_KEY not in dump

    # 4) endpoint riwayat
    hist = replay.get("/api/assistant/history", params={"alertId": aid})
    assert hist.status_code == 200 and SENTINEL not in hist.text

    # 5) sebaliknya, nilai itu MEMANG tampil di UI detail alert (jalur yang diizinkan)
    detail = replay.get(f"/api/alerts/{aid}").json()
    assert detail["groundTruth"] == SENTINEL


def test_sentinel_in_user_message_is_data_not_a_leak_source(replay: TestClient) -> None:
    """Pengujian kebalikan: yang ditulis pengguna sendiri disimpan apa adanya (itu bukan ground truth sistem)."""
    aid = _plant(replay)
    replay.app.state.llm_provider = FakeLLMProvider(["ok"])  # type: ignore[attr-defined]
    replay.post(
        "/api/assistant/chat",
        json={"alertId": aid, "message": "catatan saya", "intent": "free"},
        headers=ORIGIN,
    )
    assert "catatan saya" in _db_dump() and SENTINEL not in _db_dump()


def test_llm_package_does_not_import_flow_or_alert_tables() -> None:
    import ast
    from pathlib import Path

    import app.llm as pkg

    forbidden = {"Flow", "Alert", "Incident", "IncidentAlert"}
    for py in Path(pkg.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.ImportFrom)
                and (node.module or "") == "app.db.models"
            ):
                names = {a.name for a in node.names}
                assert not (names & forbidden), (py.name, names & forbidden)
