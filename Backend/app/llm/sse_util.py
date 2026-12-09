"""Helper frame Server-Sent Events untuk endpoint asisten."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

Json = dict[str, Any]


def sse(event: str, data: Json) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def msg_id() -> str:
    return f"msg-{int(datetime.now(UTC).timestamp() * 1000)}"


def chunk_text(text: str, words: int = 6) -> list[str]:
    toks = re.findall(r"\s*\S+\s*", text) or [text]
    return ["".join(toks[i : i + words]) for i in range(0, len(toks), words)]


def done_payload(**over: Any) -> Json:
    """Payload event `done` lengkap dengan nilai default (fallback/truncated/cached ...)."""
    base: Json = {
        "messageId": msg_id(),
        "fallback": False,
        "reason": None,
        "reportable": False,
        "model": None,
        "provider": None,
        "local": False,
        "outOfScopeIpDetected": False,
        "truncated": False,
        "cached": False,
        "retryAfter": None,
    }
    base.update(over)
    return base
