"""Wrapper async google-genai (3.7.0): timeout, retry terbatas (maks 2, backoff), tanpa retry error auth.

Verifikasi API: docs/ASSISTANT.md bagian 1.1. Key hanya dibaca dari Settings; tidak pernah dilog.
Pesan error SDK TIDAK diteruskan (hanya `reason` tetap), karena bisa memuat detail upstream.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, TypeVar

from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.llm.base import LLMError, StreamInfo
from app.llm.prompts import SYSTEM_PROMPT, ChatTurn
from app.llm.schemas import LLMReport
from app.llm.usage import GeminiUsage

logger = logging.getLogger("idsylox.llm.client")
T = TypeVar("T")

MAX_RETRIES = 2
BACKOFF_SEC = (1.0, 2.0)  # + jitter
TRANSIENT_CODES = {
    500,
    502,
    503,
    504,
}  # 429 (kuota) TIDAK di-retry: tidak akan pulih dalam hitungan detik
OK_FINISH = {None, "STOP", "FINISH_REASON_UNSPECIFIED"}
# Tidak ada tools yang dipakai: matikan Automatic Function Calling (types.AutomaticFunctionCallingConfig.disable).
_NO_AFC = types.AutomaticFunctionCallingConfig(disable=True)
_DELAY = re.compile(r"^(\d+(?:\.\d+)?)s$")


def retry_delay_sec(exc: errors.APIError) -> float | None:
    """`retryDelay` (mis. '37s') dari detail google.rpc.RetryInfo pada error 429; None bila tidak ada."""
    details = getattr(exc, "details", None)
    body = details.get("error", details) if isinstance(details, dict) else {}
    for item in (body.get("details") or []) if isinstance(body, dict) else []:
        m = (
            _DELAY.match(str(item.get("retryDelay", "")))
            if isinstance(item, dict)
            else None
        )
        if m:
            return float(m.group(1))
    return None


def _name(value: Any) -> str | None:
    return None if value is None else str(getattr(value, "name", value))


def classify(exc: BaseException) -> tuple[str, bool]:
    """(reason, retryable). Auth (401/403, API key tidak valid) tidak pernah di-retry."""
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return "timeout", True
    if isinstance(exc, errors.APIError):
        code = int(exc.code or 0)
        text = (exc.message or "").lower()
        if code in (401, 403) or (code == 400 and "api key" in text):
            return "auth_error", False
        if code == 429 or getattr(exc, "status", None) == "RESOURCE_EXHAUSTED":
            return "quota", False
        return "upstream_error", code in TRANSIENT_CODES or code >= 500
    if "timeout" in type(exc).__name__.lower():
        return "timeout", True
    mod = type(exc).__module__.split(".")[0]
    if isinstance(exc, OSError) or mod in {
        "httpx",
        "httpx2",
        "httpcore",
        "httpcore2",
        "aiohttp",
    }:
        return "upstream_error", True
    return "upstream_error", False


def check_response(resp: types.GenerateContentResponse) -> str:
    """Teks respons, atau LLMError('blocked') bila diblokir / finish_reason tidak normal / kosong."""
    pf = resp.prompt_feedback
    if pf is not None and pf.block_reason is not None:
        raise LLMError("blocked")
    cands = resp.candidates or []
    if not cands or _name(cands[0].finish_reason) not in OK_FINISH:
        raise LLMError("blocked")
    text = resp.text or ""
    if not text.strip():
        raise LLMError("blocked")
    return text


class GeminiClient:
    """Implementasi LLMProvider dengan google-genai. Client SDK dibuat malas, satu per instance."""

    def __init__(
        self,
        settings: Settings,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        usage: GeminiUsage | None = None,
    ) -> None:
        self.name, self.is_local, self.max_history_turns = "gemini", False, 10
        self.system_prompt = SYSTEM_PROMPT
        self.model = settings.gemini_model
        self._s = settings
        self._sleep = sleep
        self._client: genai.Client | None = None
        # Budget harian + cooldown ada di DB (bertahan saat restart/client dibuat ulang).
        self._usage = usage or GeminiUsage()

    def fit_budget(self) -> int | None:
        return None

    async def _acquire(self) -> None:
        """Sebelum SETIAP request yang benar-benar dikirim (termasuk retry): cek cooldown + konsumsi budget.

        Atomik di DB. Penolakan lokal (cooldown / budget habis) melempar LLMError tanpa memanggil API
        dan tanpa menambah hitungan.
        """
        await asyncio.to_thread(
            self._usage.acquire,
            self.name,
            self.model,
            self._s.gemini_daily_request_budget,
        )

    async def _enter_cooldown(self, exc: BaseException) -> float:
        delay = retry_delay_sec(exc) if isinstance(exc, errors.APIError) else None
        wait = delay if delay is not None else self._s.gemini_quota_cooldown_sec
        try:
            return await asyncio.to_thread(
                self._usage.set_cooldown, self.name, self.model, wait
            )
        except Exception:
            logger.warning(
                "cooldown kuota gagal disimpan; hanya berlaku untuk respons ini",
                exc_info=True,
            )
            return wait

    def _models(self) -> Any:
        if self._client is None:
            self._client = genai.Client(
                api_key=self._s.gemini_api_key,
                http_options=types.HttpOptions(
                    timeout=int(self._s.gemini_timeout_sec * 1000)
                ),  # ms
            )
        return self._client.aio.models

    @staticmethod
    def _contents(turns: list[ChatTurn]) -> list[types.Content]:
        return [
            types.Content(role=t.role, parts=[types.Part.from_text(text=t.text)])
            for t in turns
        ]

    async def _backoff(self, attempt: int) -> None:
        await self._sleep(
            BACKOFF_SEC[min(attempt, len(BACKOFF_SEC) - 1)] + random.uniform(0, 0.25)
        )

    def _log_failure(
        self, kind: str, exc: BaseException, reason: str, retryable: bool, attempt: int
    ) -> None:
        # Hanya metadata. str(exc) TIDAK dilog (bisa memuat detail upstream).
        logger.warning(
            "gemini %s gagal reason=%s retryable=%s attempt=%d type=%s code=%s",
            kind,
            reason,
            retryable,
            attempt + 1,
            type(exc).__name__,
            getattr(exc, "code", None),
        )

    async def _fail(self, exc: BaseException, reason: str) -> LLMError:
        if reason == "quota":
            wait = await self._enter_cooldown(exc)
            logger.warning(
                "gemini kuota habis: cooldown %.0f dtk (tanpa memanggil API)", wait
            )
            return LLMError("quota", retry_after=wait)
        return LLMError(reason)

    async def _retry(self, call: Callable[[], Awaitable[T]]) -> T:
        for attempt in range(MAX_RETRIES + 1):
            await self._acquire()
            try:
                return await call()
            except LLMError:
                raise
            except Exception as exc:  # noqa: BLE001 - dikategorikan lewat classify()
                reason, retryable = classify(exc)
                self._log_failure("generate", exc, reason, retryable, attempt)
                if not retryable or attempt >= MAX_RETRIES:
                    raise await self._fail(exc, reason) from None
                await self._backoff(attempt)
        raise LLMError("upstream_error")  # pragma: no cover

    @staticmethod
    def _thinking(level: str) -> types.ThinkingConfig | None:
        """thinking_level (gemini-3.x). Kosong = tidak dikirim. Diverifikasi: docs/ASSISTANT.md bagian 13."""
        return types.ThinkingConfig(thinking_level=level.upper()) if level else None  # type: ignore[arg-type]

    async def generate_report(self, system: str, turns: list[ChatTurn]) -> str:
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self._s.gemini_report_temperature,
            max_output_tokens=self._s.gemini_report_max_tokens,
            response_mime_type="application/json",
            response_schema=LLMReport,
            thinking_config=self._thinking(self._s.gemini_report_thinking),
            automatic_function_calling=_NO_AFC,
        )

        async def call() -> str:
            resp = await asyncio.wait_for(
                self._models().generate_content(
                    model=self.model, contents=self._contents(turns), config=cfg
                ),
                self._s.gemini_timeout_sec,
            )
            return check_response(resp)

        return await self._retry(call)

    async def _open_stream(
        self, cfg: types.GenerateContentConfig, turns: list[ChatTurn]
    ) -> AsyncIterator[Any]:
        stream = await asyncio.wait_for(
            self._models().generate_content_stream(
                model=self.model, contents=self._contents(turns), config=cfg
            ),
            self._s.gemini_timeout_sec,
        )
        return stream.__aiter__()  # type: ignore[no-any-return]

    async def stream_chat(
        self, system: str, turns: list[ChatTurn], info: StreamInfo | None = None
    ) -> AsyncIterator[str]:
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self._s.gemini_chat_temperature,
            max_output_tokens=self._s.gemini_chat_max_tokens,
            thinking_config=self._thinking(self._s.gemini_chat_thinking),
            automatic_function_calling=_NO_AFC,
        )
        info = info if info is not None else StreamInfo()
        yielded = False
        n_deltas = n_chars = 0
        for attempt in range(MAX_RETRIES + 1):
            await self._acquire()
            try:
                it = await self._open_stream(cfg, turns)
                last_finish: str | None = None
                while True:
                    try:  # batas waktu per chunk, bukan untuk seluruh stream
                        chunk = await asyncio.wait_for(
                            it.__anext__(), self._s.gemini_timeout_sec
                        )
                    except StopAsyncIteration:
                        break
                    pf = chunk.prompt_feedback
                    if pf is not None and pf.block_reason is not None:
                        raise LLMError("blocked")
                    cands = chunk.candidates or []
                    if cands and cands[0].finish_reason is not None:
                        last_finish = _name(cands[0].finish_reason)
                    um = chunk.usage_metadata
                    if um is not None:
                        info.prompt_tokens = um.prompt_token_count
                        info.output_tokens = um.candidates_token_count
                        info.thoughts_tokens = um.thoughts_token_count
                    text = chunk.text
                    if text:
                        yielded = True
                        n_deltas += 1
                        n_chars += len(text)
                        yield text
                info.finish_reason = last_finish
                # Metadata saja (BUKAN isi teks): dipakai untuk membandingkan server vs UI.
                logger.info(
                    "gemini stream selesai model=%s finish=%s deltas=%d chars=%d prompt=%s output=%s "
                    "thoughts=%s",
                    self.model,
                    last_finish,
                    n_deltas,
                    n_chars,
                    info.prompt_tokens,
                    info.output_tokens,
                    info.thoughts_tokens,
                )
                # MAX_TOKENS setelah ada delta = terpotong normal; selain STOP = diblokir/abnormal.
                bad_finish = (
                    last_finish not in OK_FINISH and last_finish != "MAX_TOKENS"
                )
                if not yielded or bad_finish:
                    raise LLMError("blocked")
                return
            except LLMError:
                raise
            except Exception as exc:  # noqa: BLE001 - dikategorikan lewat classify()
                reason, retryable = classify(exc)
                self._log_failure("stream", exc, reason, retryable, attempt)
                # Sesudah ada delta terkirim, retry akan menduplikasi teks: langsung gagal.
                if yielded or not retryable or attempt >= MAX_RETRIES:
                    raise await self._fail(exc, reason) from None
                await self._backoff(attempt)
