"""Integrasi OPSIONAL dengan Gemini sungguhan. Hanya jalan bila RUN_GEMINI_LIVE=1 (key & model dari .env).

    $env:RUN_GEMINI_LIVE=1; python -m pytest tests/test_gemini_live.py -q
conftest.py mengosongkan key untuk test lain; di sini key dibaca langsung dari Backend/.env.
"""

from __future__ import annotations

import asyncio
import os

import pytest
from dotenv import dotenv_values

from app.core.config import BACKEND_DIR, Settings
from app.llm.client import GeminiClient
from app.llm.prompts import ChatTurn

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_GEMINI_LIVE") != "1", reason="set RUN_GEMINI_LIVE=1"
)


def test_live_stream_returns_text() -> None:
    env = dotenv_values(BACKEND_DIR / ".env")
    key, model = env.get("GEMINI_API_KEY") or "", env.get("GEMINI_MODEL") or ""
    if not key or not model:
        pytest.skip("GEMINI_API_KEY/GEMINI_MODEL belum diisi di Backend/.env")
    client = GeminiClient(
        Settings(
            gemini_api_key=key,
            gemini_model=model,
            gemini_enabled=True,
            secret_key="x" * 40,
        )
    )

    async def run() -> str:
        return "".join(
            [
                d
                async for d in client.stream_chat(
                    "Reply with one short word.", [ChatTurn("user", "Hi")]
                )
            ]
        )

    assert asyncio.run(run()).strip()
