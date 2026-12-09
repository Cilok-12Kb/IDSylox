"""Daftar model Gemini yang mendukung generateContent untuk API key di Backend/.env.

Jalankan (dari folder Backend, venv aktif):  python scripts/list_gemini_models.py
Key dibaca dari env/.env dan TIDAK PERNAH dicetak. Pilih salah satu nama lalu isi GEMINI_MODEL di .env.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from google import genai
from google.genai import errors

from app.core.config import get_settings


async def list_models(api_key: str) -> list[tuple[str, str]]:
    client = genai.Client(api_key=api_key)
    out: list[tuple[str, str]] = []
    pager = await client.aio.models.list()
    async for m in pager:
        if "generateContent" in (m.supported_actions or []) and m.name:
            out.append((m.name.removeprefix("models/"), m.display_name or ""))
    return sorted(out)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    key = get_settings().gemini_api_key.strip()
    if not key:
        print("GEMINI_API_KEY kosong. Isi di Backend/.env lalu jalankan lagi.")
        return 1
    try:
        models = asyncio.run(list_models(key))
    except errors.APIError as exc:
        print(
            f"Gagal mengambil daftar model (HTTP {exc.code}, {exc.status}). Periksa key/jaringan."
        )
        return 2
    except Exception as exc:  # noqa: BLE001 - jaringan putus dll.; jangan cetak detail (bisa memuat URL/header)
        print(f"Gagal menghubungi API ({type(exc).__name__}).")
        return 2
    print(
        f"{len(models)} model mendukung generateContent. Isi GEMINI_MODEL di .env dengan salah satunya:\n"
    )
    for name, display in models:
        print(f"  {name:<50} {display}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
