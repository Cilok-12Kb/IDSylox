"""Provider LLM lokal: Ollama (httpx async). Konteks alert TIDAK keluar dari mesin ini.

API terverifikasi (Ollama 0.40.21): lihat docs/ASSISTANT.md bagian "Local LLM (Ollama)".
Hanya satu request ke Ollama pada satu waktu (GPU 6 GB); maks 2 menunggu, selebihnya `busy`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import LOCAL_HOSTS, Settings
from app.llm.base import LLMError, StreamInfo
from app.llm.prompts import SYSTEM_PROMPT_COMPACT, ChatTurn
from app.llm.schemas import LLMReport

logger = logging.getLogger("idsylox.llm.ollama")
MAX_WAITING = 2  # request yang boleh antre di belakang request yang sedang berjalan
PROMPT_MARGIN = 500  # sisa konteks untuk selisih estimasi token
TAGS_TTL_SEC = 30.0


def report_json_schema() -> dict[str, Any]:
    """JSON schema untuk `format`: hanya field yang diisi LLM (timeline/severity/analystNotes dibuat server)."""
    return LLMReport.model_json_schema()


def _role(role: str) -> str:
    return "assistant" if role == "model" else role


class OllamaProvider:
    """Implementasi LLMProvider untuk Ollama lokal."""

    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        host = httpx.URL(settings.ollama_base_url).host
        if (
            host not in LOCAL_HOSTS
        ):  # pertahanan kedua; config juga menolak saat startup
            raise ValueError("OLLAMA_BASE_URL harus lokal (127.0.0.1/localhost)")
        self.name, self.is_local, self.max_history_turns = "ollama", True, 6
        self.system_prompt = SYSTEM_PROMPT_COMPACT
        self.model = settings.ollama_model
        self._s = settings
        self._http = httpx.AsyncClient(
            base_url=settings.ollama_base_url.rstrip("/"),
            transport=transport,
            timeout=httpx.Timeout(settings.ollama_timeout_sec, connect=5.0),
        )
        self._slot = asyncio.Semaphore(1)
        self._waiting = 0
        self._tags: tuple[float, set[str]] | None = None

    def fit_budget(self) -> int | None:
        """Token prompt maksimum = num_ctx - num_predict(chat) - margin."""
        return self._s.ollama_num_ctx - self._s.ollama_chat_max_tokens - PROMPT_MARGIN

    async def aclose(self) -> None:
        await self._http.aclose()

    # ---- antrean: 1 aktif, maks 2 menunggu --------------------------------------------------------
    async def _acquire(self) -> None:
        if self._slot.locked() and self._waiting >= MAX_WAITING:
            raise LLMError("busy", retry_after=5.0)
        self._waiting += 1
        try:
            await self._slot.acquire()
        finally:
            self._waiting -= 1

    # ---- /api/tags ------------------------------------------------------------------------------
    async def installed_models(self, force: bool = False) -> set[str]:
        now = time.monotonic()
        if not force and self._tags is not None and now - self._tags[0] < TAGS_TTL_SEC:
            return self._tags[1]
        try:
            r = await self._http.get("/api/tags", timeout=5.0)
            r.raise_for_status()
        except (httpx.HTTPError, OSError):
            raise LLMError("local_unavailable") from None
        names = {
            str(m.get("name"))
            for m in r.json().get("models", [])
            if isinstance(m, dict)
        }
        self._tags = (now, names)
        return names

    async def available(self) -> tuple[bool, str | None]:
        """(tersedia, reason bila tidak). Dipakai /api/assistant/status (cache 30 dtk)."""
        try:
            names = await self.installed_models()
        except LLMError as exc:
            return False, exc.reason
        if self.model not in names and f"{self.model}:latest" not in names:
            return False, "model_missing"
        return True, None

    async def warm_up(self) -> None:
        """Muat model ke VRAM (num_predict=1). Kegagalan hanya dicatat, tidak menghentikan aplikasi."""
        try:
            await self._acquire()
        except LLMError:
            return
        try:
            body = self._body(
                "ok",
                [ChatTurn("user", "ok")],
                stream=False,
                num_predict=1,
                temperature=0.0,
            )
            r = await self._http.post("/api/chat", json=body)
            logger.info("ollama warm-up model=%s status=%d", self.model, r.status_code)
        except (httpx.HTTPError, OSError):
            logger.warning("ollama warm-up gagal (Ollama belum berjalan?)")
        finally:
            self._slot.release()

    # ---- pembangun request ----------------------------------------------------------------------
    def _messages(self, system: str, turns: list[ChatTurn]) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": system},
            *({"role": _role(t.role), "content": t.text} for t in turns),
        ]

    def _body(
        self,
        system: str,
        turns: list[ChatTurn],
        *,
        stream: bool,
        num_predict: int,
        temperature: float,
        fmt: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": self._messages(system, turns),
            "stream": stream,
            "think": self._s.ollama_think,
            "keep_alive": self._s.ollama_keep_alive,
            # num_ctx SELALU sama di setiap request: nilai berbeda memaksa Ollama memuat ulang model.
            "options": {
                "num_ctx": self._s.ollama_num_ctx,
                "num_predict": num_predict,
                "temperature": temperature,
            },
        }
        if fmt is not None:
            body["format"] = fmt
        return body

    async def _check_error(self, r: httpx.Response) -> None:
        if r.status_code < 400:
            return
        await r.aread()
        if r.status_code == 404:
            logger.warning("ollama: model %s tidak ditemukan", self.model)
            raise LLMError("model_missing", detail=self.model)
        logger.warning("ollama: HTTP %d", r.status_code)
        raise LLMError("upstream_error")

    # ---- chat streaming -------------------------------------------------------------------------
    async def stream_chat(
        self, system: str, turns: list[ChatTurn], info: StreamInfo | None = None
    ) -> AsyncIterator[str]:
        info = info if info is not None else StreamInfo()
        body = self._body(
            system,
            turns,
            stream=True,
            num_predict=self._s.ollama_chat_max_tokens,
            temperature=0.2,
        )
        await self._acquire()
        started = time.monotonic()
        yielded = False
        try:
            async with self._http.stream("POST", "/api/chat", json=body) as r:
                await self._check_error(r)
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        raise LLMError("upstream_error") from None
                    if "error" in obj:  # error di tengah stream (status HTTP sudah 200)
                        logger.warning("ollama: error di tengah stream")
                        raise LLMError("upstream_error")
                    text = (obj.get("message") or {}).get("content") or ""
                    if text:
                        if not yielded:
                            info.first_token_sec = time.monotonic() - started
                        yielded = True
                        yield text
                    if obj.get("done"):
                        info.finish_reason = obj.get("done_reason")
                        info.prompt_tokens = obj.get("prompt_eval_count")
                        info.output_tokens = obj.get("eval_count")
                        info.total_sec = (obj.get("total_duration") or 0) / 1e9
        except LLMError:
            raise
        except httpx.TimeoutException:
            raise LLMError("timeout") from None
        except (
            httpx.ConnectError,
            httpx.RemoteProtocolError,
            httpx.ReadError,
            OSError,
        ):
            raise LLMError(
                "upstream_error" if yielded else "local_unavailable"
            ) from None
        finally:
            self._slot.release()
        logger.info(
            "ollama chat selesai model=%s prompt_tokens=%s eval_tokens=%s first_token=%.2fs total=%.2fs "
            "done_reason=%s",
            self.model,
            info.prompt_tokens,
            info.output_tokens,
            info.first_token_sec or -1.0,
            time.monotonic() - started,
            info.finish_reason,
        )
        if not yielded:
            raise LLMError("blocked")

    # ---- laporan terstruktur --------------------------------------------------------------------
    async def generate_report(self, system: str, turns: list[ChatTurn]) -> str:
        body = self._body(
            system,
            turns,
            stream=False,
            num_predict=self._s.ollama_report_max_tokens,
            temperature=0.0,
            fmt=report_json_schema(),
        )
        await self._acquire()
        started = time.monotonic()
        try:
            r = await self._http.post("/api/chat", json=body)
            await self._check_error(r)
            obj = r.json()
        except LLMError:
            raise
        except httpx.TimeoutException:
            raise LLMError("timeout") from None
        except (httpx.HTTPError, OSError, ValueError):
            raise LLMError("local_unavailable") from None
        finally:
            self._slot.release()
        logger.info(
            "ollama report selesai model=%s prompt_tokens=%s eval_tokens=%s total=%.2fs done_reason=%s",
            self.model,
            obj.get("prompt_eval_count"),
            obj.get("eval_count"),
            time.monotonic() - started,
            obj.get("done_reason"),
        )
        text = str((obj.get("message") or {}).get("content") or "")
        if not text.strip():
            raise LLMError("blocked")
        return text
