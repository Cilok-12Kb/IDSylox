"""Sanitasi data jaringan sebelum dikirim ke LLM + guard IP di luar lingkup lab.

Semua string yang berasal dari jaringan/pengguna diperlakukan sebagai DATA, bukan instruksi.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from typing import Any

LAB_NETWORK = ipaddress.ip_network("192.168.56.0/24")
REDACTED = "[redacted]"
MAX_STR = 200
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]*\d)")
_TRAILING_IPISH = re.compile(
    r"(?<![\w.])\d{1,3}(?:\.\d{0,3}){1,3}$"
)  # token angka-titik di ujung teks
_PROMPT_TAGS = re.compile(
    r"</?\s*(user_message|alert_context|answer_mode)\s*>", re.IGNORECASE
)


def clean_text(value: str, max_len: int = MAX_STR) -> str:
    """Buang karakter kontrol dan potong panjang string."""
    return _CONTROL.sub("", value)[:max_len]


def clean_json(value: Any) -> Any:
    """Bersihkan semua string di struktur JSON (rekursif)."""
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]
    return value


def escape_user_text(text: str) -> str:
    """Pesan pengguna: buang karakter kontrol dan netralkan tag pembatas prompt."""
    return _PROMPT_TAGS.sub("[tag removed]", _CONTROL.sub("", text))


def _valid_ip(text: str) -> ipaddress.IPv4Address | None:
    try:
        return ipaddress.IPv4Address(text)
    except ValueError:
        return None


def find_ips(text: str) -> list[str]:
    return [m.group(0) for m in _IPV4.finditer(text) if _valid_ip(m.group(0))]


def is_allowed_ip(ip: str, allowed: Iterable[str]) -> bool:
    addr = _valid_ip(ip)
    return addr is not None and addr in LAB_NETWORK and ip in set(allowed)


def out_of_scope_ips(text: str, allowed: Iterable[str]) -> list[str]:
    """IP di teks yang di luar 192.168.56.0/24 ATAU tidak ada di konteks."""
    allowed_set = set(allowed)
    return [ip for ip in find_ips(text) if not is_allowed_ip(ip, allowed_set)]


def strip_trailing_partial_ip(text: str) -> str:
    """Buang token mirip-IP yang terpotong di AKHIR teks (mis. '192.168.56.10' dari '...102' yang terputus)."""
    return _TRAILING_IPISH.sub("", text)


def redact_ips(text: str, allowed: Iterable[str]) -> tuple[str, int]:
    """Ganti IP di luar lingkup dengan [redacted]. Kembalikan (teks, jumlah diganti)."""
    allowed_set = set(allowed)
    count = 0

    def sub(m: re.Match[str]) -> str:
        nonlocal count
        ip = m.group(0)
        if _valid_ip(ip) is None or is_allowed_ip(ip, allowed_set):
            return ip
        count += 1
        return REDACTED

    return _IPV4.sub(sub, text), count
